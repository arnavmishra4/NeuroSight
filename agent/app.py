"""NeuroBio agent API (deployed on Render).

POST /run {"case": "ns-00421" | "gbm-001" | "halt-example"}  ->  text/event-stream of trace events.
Only the saved cases on this server can be run, so the endpoint cannot be used as a general chatbot.
"""
from __future__ import annotations

import json
import logging
import os
import threading
import time
from collections import defaultdict, deque
from datetime import datetime, timezone
from pathlib import Path

try:  # local runs read .env; on Render the key comes from the dashboard
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel

from neurobio.agent import MODEL, run_case
from neurobio.prompts import should_run

CASES_DIR = Path(__file__).resolve().parent / "cases"
CASES = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in CASES_DIR.glob("*.json")}

DAILY_CAP = int(os.getenv("DAILY_CAP", "50"))
PER_IP_LIMIT = int(os.getenv("PER_IP_LIMIT", "3"))
PER_IP_WINDOW_S = int(os.getenv("PER_IP_WINDOW_S", "600"))
MAX_CONCURRENT = int(os.getenv("MAX_CONCURRENT", "2"))
log = logging.getLogger("uvicorn.error")
ORIGINS = [o.strip() for o in os.getenv("ALLOWED_ORIGINS", "*").split(",") if o.strip()]

app = FastAPI(title="NeuroBio agent", docs_url=None, redoc_url=None)
app.add_middleware(CORSMiddleware, allow_origins=ORIGINS, allow_methods=["GET", "POST"], allow_headers=["Content-Type"])

_lock = threading.Lock()
_slots = threading.BoundedSemaphore(MAX_CONCURRENT)
_ip_hits: dict[str, deque] = defaultdict(deque)
_day = {"date": "", "count": 0}


def _client_ip(req: Request) -> str:
    fwd = req.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() if fwd else (req.client.host if req.client else "unknown")


def _admit(ip: str) -> str | None:
    """Return None if the run may start, else a reason code."""
    now = time.time()
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    with _lock:
        if _day["date"] != today:
            _day.update(date=today, count=0)
        if _day["count"] >= DAILY_CAP:
            return "daily_cap"
        hits = _ip_hits[ip]
        while hits and now - hits[0] > PER_IP_WINDOW_S:
            hits.popleft()
        if len(hits) >= PER_IP_LIMIT:
            return "rate_limited"
        if not _slots.acquire(blocking=False):
            return "busy"
        hits.append(now)
        _day["count"] += 1
    return None


@app.on_event("startup")
def _warm():
    # Load the library once so the first real run is not slow.
    def load():
        try:
            from neurobio.tools import get_library
            get_library()
        except Exception as e:
            print("warmup failed:", type(e).__name__)
    threading.Thread(target=load, daemon=True).start()


@app.get("/")
def root():
    return {"service": "NeuroBio agent", "model": MODEL, "cases": sorted(CASES), "run": "POST /run {\"case\": ...}",
            "note": "Research use only. Not medical advice."}


@app.get("/health")
def health():
    with _lock:
        left = DAILY_CAP - (_day["count"] if _day["date"] == datetime.now(timezone.utc).strftime("%Y-%m-%d") else 0)
    return {"ok": True, "model": MODEL, "runs_left_today": max(left, 0)}


class RunRequest(BaseModel):
    case: str


MESSAGES = {
    "daily_cap": "The live agent has reached today's run limit.",
    "rate_limited": "Too many runs from this address. Try again in a few minutes.",
    "busy": "The agent is busy with other runs. Try again shortly.",
}


@app.post("/run")
def run(body: RunRequest, request: Request):
    case = CASES.get(body.case)
    if case is None:
        return JSONResponse({"error": "unknown_case", "cases": sorted(CASES)}, status_code=404)
    needs_llm, _ = should_run(case)  # a halted case costs nothing, so it skips the limits
    if needs_llm:
        reason = _admit(_client_ip(request))
        if reason:
            return JSONResponse({"error": reason, "message": MESSAGES[reason]},
                                status_code=429 if reason != "busy" else 503)

    def stream():
        try:
            for ev in run_case(case):
                yield f"data: {json.dumps(ev, ensure_ascii=False)}\n\n"
        except Exception as e:
            log.exception("Run failed for case %s", body.case)  # full reason goes to the server log only
            yield f"data: {json.dumps({'type': 'error', 'message': f'Agent run failed ({type(e).__name__}).'})}\n\n"
        finally:
            if needs_llm:
                _slots.release()
            yield 'data: {"type": "done"}\n\n'

    return StreamingResponse(stream(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
