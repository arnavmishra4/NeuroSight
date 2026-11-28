"""Turn a saved case file into the agent's task prompt. Only values present in the file are used."""
from __future__ import annotations

ANSWER_FORMAT = """
Answer format (use these exact labels):
FINAL HYPOTHESIS: <one or two sentences, revised after research if needed>
CONFIDENCE: <low | moderate | high> — <one-line reason>
ALTERNATIVE RULED OUT: <one alternative and why the evidence argues against it>
CLAIMS:
- <one factual claim> [<ID>] [<ID>]
- ...

Rules:
- Cite only IDs that appeared in your tool results, written exactly as shown in square brackets
  (PMID:12345678, NCT01234567, PMC1234567, DOI:10.xxxx/...). Never invent or recall an ID from memory.
- 3 to 6 claims. Every claim needs at least one citation.
- This is research support, not medical advice. Do not add disclaimers inside CLAIMS.
"""

PROCESS = """
Process:
Step 1. Before calling any tool, write one line starting with "INITIAL HYPOTHESIS:" based only on the data above.
Step 2. Search for evidence for and against it. Use short keyword queries. You have at most 3 rounds of tool calls;
        call several tools in the same round when useful.
Step 3. Write the final answer in the format below.
"""


def _v(x, default="not reported"):
    return default if x is None or x == "" else x


def should_run(case: dict) -> tuple[bool, str]:
    routing = case.get("routing") or {}
    if routing.get("neurobio_agent_should_run") is False:
        return False, routing.get("halt_reason") or "Routing gate halted the agent. Human review required."
    return True, ""


def build_prompt(case: dict) -> str:
    if "m3" in case and "routing" in case:
        return _payload_prompt(case)
    return _report_prompt(case)


def _payload_prompt(p: dict) -> str:
    m1, m2, m3, m5 = (p.get(k) or {} for k in ("m1", "m2", "m3", "m5"))
    d = m2.get("deltas") or {}
    t = p.get("treatment") or {}
    instructions = list((p.get("routing") or {}).get("agent_instructions") or [])
    cons = p.get("consensus") or {}
    if cons.get("fires") and cons.get("agent_instruction"):
        instructions.append(cons["agent_instruction"])
    instr = "\n".join(f"- {i}" for i in instructions if "Max reasoning loop" not in i)
    return f"""You are NeuroBio, a neuro-oncology research assistant. A pipeline (NeuroSight) analysed a glioblastoma case
and handed you its outputs. Some values are example values from a research pipeline.

CASE {p.get("patient_id", "unknown")}
- Segmentation: enhancing {_v(m1.get("volume_enhancing_cc"))} cc, edema {_v(m1.get("volume_edema_cc"))} cc,
  necrotic {_v(m1.get("volume_necrotic_cc"))} cc (confidence {_v(m1.get("segmentation_confidence"))})
- Growth model (Fisher-KPP PINN) parameter changes over {_v(d.get("delta_t_days"))} days:
  delta_mu_d={_v(d.get("delta_mu_d"))}, delta_mu_r={_v(d.get("delta_mu_r"))}, delta_gamma={_v(d.get("delta_gamma"))}
- Progression classifier: {_v(m3.get("progression_class"))}, confidence {_v(m3.get("confidence"))}
  (band {_v(m3.get("confidence_band"))}, pattern {_v(m3.get("delta_pattern_flag"))})
- cfDNA: {_v(m5.get("clinical_subtype"))} (detection confidence {_v(m5.get("detection_confidence"))})
- MGMT {_v(t.get("known_mgmt_status"))}, IDH {_v(t.get("known_idh_status"))};
  regimen {_v(t.get("current_regimen"))}, {_v(t.get("days_since_rt_end"))} days post-RT,
  {_v(t.get("tmz_cycles_completed"))} TMZ cycles completed
- Consensus between MRI and cfDNA: {_v(cons.get("status"))}

INSTRUCTIONS FROM THE PIPELINE:
{instr}
{PROCESS}{ANSWER_FORMAT}"""


def _report_prompt(c: dict) -> str:
    v = c.get("volumes") or {}
    k = c.get("key_parameters") or {}
    hist = "; ".join(
        f"scan {h.get('scan')} ({h.get('date')}): {h.get('classification')} {h.get('confidence')}"
        for h in c.get("m3_classification_history") or []
    )
    return f"""You are NeuroBio, a neuro-oncology research assistant. A pipeline (NeuroSight) analysed a glioblastoma case
and handed you its summary report.

CASE {c.get("case_id", "unknown")} (scan {_v(c.get("scan_index"))}, {_v(c.get("date"))})
- Dominant signal: {_v(c.get("dominant_signal"))}, confidence {_v(c.get("confidence"))}
- Volumes: enhancing {_v(v.get("enhancing_core_cc"))} cc, edema {_v(v.get("edema_cc"))} cc,
  necrotic {_v(v.get("necrotic_core_cc"))} cc
- Growth-model parameters: mu_R={_v(k.get("mu_R"))}, mu_D={_v(k.get("mu_D"))}, gamma={_v(k.get("gamma"))}
  (deltas {_v(k.get("delta_mu_R"))}, {_v(k.get("delta_mu_D"))}, {_v(k.get("delta_gamma"))})
- Classifier history: {hist or "not reported"}
- Molecular profile: {_v(c.get("molecular_profile"))}
- Treatment at scan: {_v(c.get("treatment_at_scan"))}
- Search context from the pipeline: {_v(c.get("agent_search_context"))}
{PROCESS}{ANSWER_FORMAT}"""
