# NeuroSight + NeuroBio — project site

The public front page for NeuroSight (a brain-tumour MRI pipeline) and NeuroBio (a literature-reasoning AI agent).

- **NeuroSight modules (M1–M5)** are in active research. The page replays saved example outputs and labels every module card with what it is.
- **NeuroBio** is the live part: it takes the pipeline's payload JSON, searches PubMed, ClinicalTrials.gov, Europe PMC and a guideline index, and returns a conclusion where every citation is checked against what it actually retrieved.

The site is a single static `index.html` (no build step). Fonts load from Google Fonts; everything else is inline.

## Run locally
Open `index.html` in a browser, or serve the folder: `python -m http.server`.

## Related repos
- NeuroBio agent: https://github.com/arnavmishra4/NeuroBio-Agent-
- M1 segmentation: https://github.com/arnavmishra4/M1-Segmentation
- M2 PINN growth model: https://github.com/arnavmishra4/M2_PINN

Research use only — not medical advice. M1 trained on BraTS 2024 data. M2 adapted from Zhang et al., *Medical Image Analysis* 2025.
