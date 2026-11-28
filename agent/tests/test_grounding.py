from neurobio.grounding import check, find_citations

ANSWER = """INITIAL notes
FINAL HYPOTHESIS: True progression driven by TMZ resistance.
CONFIDENCE: moderate — MGMT unmethylated status supports it.
ALTERNATIVE RULED OUT: Pseudoprogression, because the window is past 12 weeks.
CLAIMS:
- Unmethylated MGMT predicts poor TMZ response [PMID:15758010]
- Trials exist for recurrent IDH-wildtype GBM [NCT01234567] [PMID: 99999999]
- Anti-angiogenic therapy alters imaging [DOI:10.1007/S13311-017-0524-0]
- A claim with no source
"""


def test_find_citations_normalizes():
    assert find_citations("see PMID: 123456 and doi:10.1007/AbC") == ["PMID:123456", "DOI:10.1007/abc"]


def test_grounding_marks_only_retrieved_ids():
    r = check(ANSWER, {"PMID:15758010", "NCT01234567", "DOI:10.1007/s13311-017-0524-0"})
    g = [c["grounded"] for c in r["claims"]]
    assert g == [True, False, True, False]
    assert r["not_retrieved"] == ["PMID:99999999"]
    assert r["hypothesis"].startswith("True progression")
    assert r["claims"][0]["text"] == "Unmethylated MGMT predicts poor TMZ response"


def test_unstructured_answer_has_no_claims():
    r = check("just some text PMID:123456", set())
    assert r["structured"] is False and r["claims"] == []


def test_disclaimer_line_is_not_a_claim():
    r = check("FINAL HYPOTHESIS: x\nCLAIMS:\n- A fact [PMID:123456]\n- This is for research support only, not medical advice.\n", {"PMID:123456"})
    assert [c["grounded"] for c in r["claims"]] == [True]
