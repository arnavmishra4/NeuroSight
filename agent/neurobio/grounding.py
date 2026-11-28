"""Citation grounding: a citation counts only if its ID was retrieved in this run."""
from __future__ import annotations

import re

from .tools import normalize_id

CITE_RE = re.compile(
    r"PMID:?\s*\d{5,9}"
    r"|NCT\d{8}"
    r"|PMC\d{4,9}"
    r"|DOI:?\s*10\.\d{4,9}/[^\s\]\),;]+"
    r"|LIB:[\w\-]+",
    re.IGNORECASE,
)

DISCLAIMER_RE = re.compile(r"medical advice|research (support|use|purposes)", re.IGNORECASE)

SECTION_RE = re.compile(
    r"^\s*\**\s*(FINAL HYPOTHESIS|CONFIDENCE|ALTERNATIVE RULED OUT|CLAIMS)\s*\**\s*:\s*\**",
    re.IGNORECASE | re.MULTILINE,
)


def canonical(raw: str) -> str:
    s = raw.strip()
    if re.match(r"pmid", s, re.I):
        return "PMID:" + re.sub(r"\D", "", s)
    if re.match(r"doi", s, re.I):
        return normalize_id("DOI:" + re.sub(r"^doi:?\s*", "", s, flags=re.I))
    return normalize_id(s)


def find_citations(text: str) -> list[str]:
    seen, out = set(), []
    for m in CITE_RE.finditer(text):
        c = canonical(m.group(0))
        if c not in seen:
            seen.add(c)
            out.append(c)
    return out


def split_sections(text: str) -> dict:
    """Split the final answer into its labelled sections (missing ones are empty)."""
    parts, marks = {}, list(SECTION_RE.finditer(text))
    for i, m in enumerate(marks):
        end = marks[i + 1].start() if i + 1 < len(marks) else len(text)
        parts[m.group(1).upper()] = text[m.end():end].strip()
    return {
        "hypothesis": parts.get("FINAL HYPOTHESIS", ""),
        "confidence": parts.get("CONFIDENCE", ""),
        "alternative": parts.get("ALTERNATIVE RULED OUT", ""),
        "claims_block": parts.get("CLAIMS", ""),
        "structured": bool(marks),
    }


def check(final_text: str, retrieved: set) -> dict:
    sec = split_sections(final_text)
    lines = [ln.strip(" -*•\t") for ln in sec["claims_block"].splitlines()]
    claims = []
    for ln in lines:
        if not ln:
            continue
        cites = find_citations(ln)
        if not cites and DISCLAIMER_RE.search(ln):
            continue  # a disclaimer line is not a factual claim
        marked = [{"id": c, "retrieved": c in retrieved} for c in cites]
        clean = CITE_RE.sub("", ln)
        clean = re.sub(r"\[\s*[,;\s]*\]", "", clean).strip(" ,;")
        claims.append({
            "text": clean,
            "citations": marked,
            "grounded": bool(marked) and all(c["retrieved"] for c in marked),
        })
    all_cites = find_citations(final_text)
    return {
        "hypothesis": sec["hypothesis"],
        "confidence": sec["confidence"],
        "alternative": sec["alternative"],
        "structured": sec["structured"],
        "claims": claims,
        "cited": len(all_cites),
        "cited_and_retrieved": sum(1 for c in all_cites if c in retrieved),
        "not_retrieved": [c for c in all_cites if c not in retrieved],
        "retrieved_total": len(retrieved),
    }
