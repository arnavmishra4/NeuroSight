"""Search tools for the NeuroBio agent.

Every tool records the IDs it actually returned in a per-run Registry.
The grounding check later accepts a citation only if its ID is in that registry.
Tool output is untrusted text: it is passed to the model as data, never executed.
"""
from __future__ import annotations

import math
import os
import re
import xml.etree.ElementTree as ET
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

import requests
from langchain_core.tools import tool

TIMEOUT = 15
UA = {"User-Agent": "NeuroBio-research-demo/1.0"}
LIBRARY_DIR = Path(os.getenv("LIBRARY_DIR", Path(__file__).resolve().parent.parent / "library"))


@dataclass
class Registry:
    """IDs retrieved during one run, plus the last structured result per tool call."""
    ids: set = field(default_factory=set)
    last_items: list = field(default_factory=list)

    def add(self, items: list[dict]) -> None:
        self.last_items = items
        for it in items:
            self.ids.add(normalize_id(it["id"]))


def normalize_id(raw: str) -> str:
    s = raw.strip().rstrip(".,;)")
    up = s.upper().replace(" ", "")
    if up.startswith("DOI:"):
        return "DOI:" + s.split(":", 1)[1].strip().lower()
    return up


def _clip(text: str | None, n: int) -> str:
    text = " ".join((text or "").split())
    return text if len(text) <= n else text[: n - 1] + "…"


# ── PubMed ──────────────────────────────────────────────────────────────
def pubmed_search(query: str) -> list[dict]:
    r = requests.get(
        "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi",
        params={"db": "pubmed", "term": query, "retmax": 5, "retmode": "json", "sort": "relevance"},
        timeout=TIMEOUT, headers=UA,
    )
    ids = r.json().get("esearchresult", {}).get("idlist", [])
    if not ids:
        return []
    r = requests.get(
        "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi",
        params={"db": "pubmed", "id": ",".join(ids), "retmode": "xml"},
        timeout=TIMEOUT, headers=UA,
    )
    root = ET.fromstring(r.content)
    out = []
    for art in root.findall(".//PubmedArticle"):
        pmid = art.findtext(".//MedlineCitation/PMID") or ""
        title = "".join(art.find(".//ArticleTitle").itertext()) if art.find(".//ArticleTitle") is not None else ""
        abstract = " ".join("".join(a.itertext()) for a in art.findall(".//Abstract/AbstractText"))
        year = art.findtext(".//PubDate/Year") or art.findtext(".//PubDate/MedlineDate") or ""
        journal = art.findtext(".//Journal/ISOAbbreviation") or art.findtext(".//Journal/Title") or ""
        if pmid:
            out.append({"id": f"PMID:{pmid}", "title": _clip(title, 200), "meta": f"{journal} {year}".strip(),
                        "text": _clip(abstract, 700)})
    return out


# ── ClinicalTrials.gov ──────────────────────────────────────────────────
def trials_search(query: str) -> list[dict]:
    r = requests.get(
        "https://clinicaltrials.gov/api/v2/studies",
        params={"query.term": query, "pageSize": 5,
                "fields": "NCTId,BriefTitle,OverallStatus,BriefSummary"},
        timeout=TIMEOUT, headers=UA,
    )
    out = []
    for s in r.json().get("studies", []):
        p = s.get("protocolSection", {})
        nct = p.get("identificationModule", {}).get("nctId")
        if not nct:
            continue
        out.append({"id": nct, "title": _clip(p.get("identificationModule", {}).get("briefTitle"), 200),
                    "meta": p.get("statusModule", {}).get("overallStatus", ""),
                    "text": _clip(p.get("descriptionModule", {}).get("briefSummary"), 400)})
    return out


# ── Europe PMC ──────────────────────────────────────────────────────────
def europepmc_search(query: str) -> list[dict]:
    r = requests.get(
        "https://www.ebi.ac.uk/europepmc/webservices/rest/search",
        params={"query": query, "format": "json", "pageSize": 5, "resultType": "core"},
        timeout=TIMEOUT, headers=UA,
    )
    out = []
    for it in r.json().get("resultList", {}).get("result", []):
        if it.get("pmid"):
            rid = f"PMID:{it['pmid']}"
        elif it.get("pmcid"):
            rid = it["pmcid"]
        elif it.get("doi"):
            rid = f"DOI:{it['doi']}"
        else:
            rid = it.get("id", "")
        if not rid:
            continue
        kind = "preprint" if it.get("source") == "PPR" else (it.get("journalInfo", {}).get("journal", {}).get("isoabbreviation") or "")
        out.append({"id": rid, "title": _clip(it.get("title"), 200),
                    "meta": f"{kind} {it.get('pubYear', '')}".strip(),
                    "text": _clip(it.get("abstractText"), 700)})
    return out


# ── Curated review library (BM25 keyword search, no API calls) ──────────
_library = None
_TOKEN = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
_STOP = set("a an and are as at be by for from has have in into is it its of on or that the their this to was were which with".split())


def _tokens(text: str) -> list[str]:
    return [t for t in _TOKEN.findall(text.lower()) if t not in _STOP and len(t) > 1]


def get_library():
    """Load the passages once and build a BM25 index (plain JSON, no pickle)."""
    global _library
    if _library is None:
        import json
        chunks = json.loads((LIBRARY_DIR / "chunks.json").read_text(encoding="utf-8"))
        docs = [Counter(_tokens(c["title"] + " " + c["text"])) for c in chunks]
        lens = [sum(d.values()) for d in docs]
        df = Counter(t for d in docs for t in d)
        n = len(docs)
        idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}
        _library = (chunks, docs, lens, sum(lens) / n, idf)
    return _library


def library_search(query: str, k: int = 4) -> list[dict]:
    chunks, docs, lens, avg, idf = get_library()
    terms = [t for t in set(_tokens(query)) if t in idf]
    k1, b = 1.5, 0.75
    scores = []
    for i, d in enumerate(docs):
        s = 0.0
        for t in terms:
            f = d.get(t)
            if f:
                s += idf[t] * f * (k1 + 1) / (f + k1 * (1 - b + b * lens[i] / avg))
        if s > 0:
            scores.append((s, i))
    out = []
    for _, i in sorted(scores, reverse=True)[: k * 3]:
        c = chunks[i]
        rid = f"DOI:{c['doi']}" if c["doi"] else f"LIB:{c['source']}"
        prev = next((o for o in out if o["id"] == rid), None)
        if prev:  # several passages from the same paper: one citation, joined passages
            prev["text"] = _clip(prev["text"] + " … " + c["text"], 1000)
            continue
        if len(out) == k:
            continue
        out.append({"id": rid, "title": _clip(c["title"], 200),
                    "meta": _clip(c.get("subject", ""), 80), "text": _clip(c["text"], 600)})
    return out


def _format(items: list[dict], source: str, query: str) -> str:
    if not items:
        return f"No {source} results for '{query}'. Try 2-4 different keywords."
    blocks = [f"[{it['id']}] {it['title']} ({it['meta']})\n{it['text']}" for it in items]
    return f"{source} results for '{query}'. Cite them by the ID in square brackets.\n\n" + "\n\n".join(blocks)


def make_tools(registry: Registry):
    """Build the tool set for one run, bound to that run's registry."""

    def run(fn, source, query):
        try:
            items = fn(query)
        except Exception as e:  # network or parse failure: tell the model, record nothing
            registry.last_items = []
            return f"{source} search failed ({type(e).__name__}). Try another tool or query."
        registry.add(items)
        return _format(items, source, query)

    @tool
    def search_pubmed(query: str) -> str:
        """Search PubMed for peer-reviewed papers. Use short 2-5 keyword queries
        (e.g. 'MGMT unmethylated temozolomide resistance'). Returns PMIDs with abstracts."""
        return run(pubmed_search, "PubMed", query)

    @tool
    def search_clinical_trials(query: str) -> str:
        """Search ClinicalTrials.gov for trials on a condition, drug or biomarker.
        Use short keyword queries. Returns NCT IDs with status and summary."""
        return run(trials_search, "ClinicalTrials.gov", query)

    @tool
    def search_europe_pmc(query: str) -> str:
        """Search Europe PMC (journal articles and preprints) with short keyword queries.
        Good for recent work, including preprints not yet in PubMed."""
        return run(europepmc_search, "Europe PMC", query)

    @tool
    def search_review_library(query: str) -> str:
        """Search a curated library of 13 neuro-oncology review papers
        (glioma subclassification, anti-angiogenic therapy, epigenetic targets,
        tumour vaccines, cancer stem cells and more). Returns passages with DOIs."""
        return run(library_search, "Review library", query)

    return [search_pubmed, search_clinical_trials, search_europe_pmc, search_review_library]
