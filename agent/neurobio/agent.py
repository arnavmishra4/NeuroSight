"""LangGraph tool loop: llm -> tools -> llm ... -> final answer, streamed as trace events."""
from __future__ import annotations

import operator
import os
import time
from typing import Annotated, Iterator, TypedDict

from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langgraph.graph import END, StateGraph

from . import grounding
from .prompts import build_prompt, should_run
from .tools import Registry, make_tools

MODEL = os.getenv("NEUROBIO_MODEL", "gemini-3.5-flash")
# Tried in order when the primary model is overloaded (Google returns 503 under high demand).
FALLBACK_MODELS = [m.strip() for m in os.getenv("NEUROBIO_FALLBACK_MODELS", "gemini-3.8-flash,gemini-flash-latest").split(",") if m.strip()]
MAX_TOOL_ROUNDS = int(os.getenv("MAX_TOOL_ROUNDS", "3"))
SEARCH_NUDGE = ("Now call the search tools to find evidence for and against your initial hypothesis. "
                "Do not write the final answer yet.")


class State(TypedDict):
    messages: Annotated[list, operator.add]
    trace: Annotated[list, operator.add]
    tool_rounds: int
    llm_calls: int


def text_of(msg) -> str:
    c = getattr(msg, "content", "")
    if isinstance(c, str):
        return c
    if isinstance(c, list):
        return "\n".join(p.get("text", "") for p in c if isinstance(p, dict) and p.get("type") == "text")
    return str(c)


def make_llm(model: str = MODEL, retries: int = 1, timeout: int = 45):
    from langchain_google_genai import ChatGoogleGenerativeAI
    key = os.getenv("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY")
    if not key:
        raise RuntimeError("No Gemini API key configured on the server.")
    return ChatGoogleGenerativeAI(model=model, google_api_key=key, temperature=0.2,
                                  max_retries=retries, timeout=timeout)


def _bind(tools, **kw):
    """Primary model with tools; if Google reports overload or an error, try each fallback model in turn."""
    def one(model, retries=1, timeout=45):
        llm = make_llm(model, retries, timeout)
        try:
            return llm.bind_tools(tools, **kw)
        except Exception:
            return llm.bind_tools(tools)
    # Primary gets one retry; Google's 503 'high demand' spikes are often gone on the second try.
    return one(MODEL, retries=1, timeout=40).with_fallbacks([one(m) for m in FALLBACK_MODELS])


def model_of(msg) -> str:
    md = getattr(msg, "response_metadata", None) or {}
    return str(md.get("model_name") or md.get("model") or "")


def build_graph(registry: Registry, models_used: list):
    tools = make_tools(registry)
    tools_by_name = {t.name: t for t in tools}
    llm_tools = _bind(tools)
    llm_final = _bind(tools, tool_choice="none")

    def call_llm(state: State):
        msg = llm_tools.invoke(state["messages"])
        models_used.append(model_of(msg))
        ev = []
        txt = text_of(msg).strip()
        if txt:
            ev.append({"type": "thought", "round": state["tool_rounds"] + 1, "text": txt})
        for tc in getattr(msg, "tool_calls", None) or []:
            ev.append({"type": "tool_call", "round": state["tool_rounds"] + 1, "tool": tc["name"],
                       "query": str((tc.get("args") or {}).get("query", ""))})
        return {"messages": [msg], "trace": ev, "llm_calls": state["llm_calls"] + 1}

    def run_tools(state: State):
        last = state["messages"][-1]
        msgs, ev = [], []
        for tc in last.tool_calls:
            fn = tools_by_name.get(tc["name"])
            if fn is None:
                out, items = f"Unknown tool {tc['name']}.", []
            else:
                out = fn.invoke(tc["args"])
                items = registry.last_items
            msgs.append(ToolMessage(content=str(out), tool_call_id=tc["id"]))
            ev.append({"type": "tool_result", "tool": tc["name"],
                       "query": str((tc.get("args") or {}).get("query", "")),
                       "items": [{"id": i["id"], "title": i["title"], "meta": i["meta"]} for i in items]})
        return {"messages": msgs, "trace": ev, "tool_rounds": state["tool_rounds"] + 1}

    def final_answer(state: State):
        nudge = HumanMessage(content="Your search budget is used. Write the final answer now, in the required "
                                     "format, citing only IDs that appeared in your tool results.")
        msg = llm_final.invoke(state["messages"] + [nudge])
        models_used.append(model_of(msg))
        if not text_of(msg).strip():  # an empty reply happens now and then: ask once more
            msg = llm_final.invoke(state["messages"] + [nudge])
            models_used.append(model_of(msg))
        return {"messages": [nudge, AIMessage(content=text_of(msg))], "trace": [], "llm_calls": state["llm_calls"] + 1}

    def search_nudge(state: State):
        nudge = HumanMessage(content=SEARCH_NUDGE)
        return {"messages": [nudge], "trace": []}

    def after_llm(state: State):
        last = state["messages"][-1]
        if getattr(last, "tool_calls", None):
            return "tools"
        # No research yet: send it back to search once, so it never answers from memory.
        if state["tool_rounds"] == 0 and not any(getattr(m, "content", None) == SEARCH_NUDGE for m in state["messages"]):
            return "nudge"
        # Stopped without a usable answer (empty or missing the format): force the final answer.
        return END if "FINAL HYPOTHESIS" in text_of(last).upper() else "final"

    def after_tools(state: State):
        return "final" if state["tool_rounds"] >= MAX_TOOL_ROUNDS else "llm"

    g = StateGraph(State)
    g.add_node("llm", call_llm)
    g.add_node("tools", run_tools)
    g.add_node("final", final_answer)
    g.add_node("nudge", search_nudge)
    g.add_edge("nudge", "llm")
    g.set_entry_point("llm")
    g.add_conditional_edges("llm", after_llm, {"tools": "tools", "nudge": "nudge", "final": "final", END: END})
    g.add_conditional_edges("tools", after_tools, {"final": "final", "llm": "llm"})
    g.add_edge("final", END)
    return g.compile()


def run_case(case: dict) -> Iterator[dict]:
    """Yield trace events for one run. The final event is 'final' (or 'halted'), then 'stats'."""
    t0 = time.time()
    case_id = case.get("patient_id") or case.get("case_id") or "unknown"
    ok, reason = should_run(case)
    yield {"type": "start", "case": case_id, "requested_model": MODEL if ok else "none", "max_tool_rounds": MAX_TOOL_ROUNDS if ok else 0}
    if not ok:
        yield {"type": "halted", "reason": reason}
        yield {"type": "stats", "tool_rounds": 0, "llm_calls": 0, "latency_ms": int((time.time() - t0) * 1000)}
        return

    registry = Registry()
    models_used: list = []
    graph = build_graph(registry, models_used)
    state = {"messages": [HumanMessage(content=build_prompt(case))], "trace": [], "tool_rounds": 0, "llm_calls": 0}
    final_text, rounds, calls = "", 0, 0
    for update in graph.stream(state, stream_mode="updates", config={"recursion_limit": 20}):
        for node, delta in update.items():
            for ev in delta.get("trace", []):
                yield ev
            rounds = delta.get("tool_rounds", rounds)
            calls = delta.get("llm_calls", calls)
            if node in ("llm", "final"):
                last = delta["messages"][-1]
                if not getattr(last, "tool_calls", None):
                    final_text = text_of(last).strip()

    result = grounding.check(final_text, registry.ids)
    yield {"type": "final", "text": final_text, **result}
    yield {"type": "stats", "tool_rounds": rounds, "llm_calls": calls, "latency_ms": int((time.time() - t0) * 1000),
           "models": sorted({m for m in models_used if m})}
