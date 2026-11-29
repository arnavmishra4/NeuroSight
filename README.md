# NeuroSight + NeuroBio — project site

The public front page for NeuroSight (a brain-tumour MRI pipeline) and NeuroBio (a literature-reasoning AI agent).

- **NeuroSight modules (M1–M5)** are in active research. The page shows the pipeline with saved example outputs and labels each module with its status.
- **NeuroBio** is the live part: it takes the pipeline's payload JSON, searches PubMed, ClinicalTrials.gov, Europe PMC and a library of 13 neuro-oncology review articles, and returns a conclusion where every citation is checked against what it actually retrieved.

The site is four static pages in `public/` (overview, pipeline, agent, status; no build step). Fonts load from Google Fonts; everything else is inline.

## Run locally
Serve the folder: `python -m http.server -d public 5500`.

## Related repos
- NeuroBio agent: https://github.com/arnavmishra4/NeuroBio-Agent-
- M1 segmentation: https://github.com/arnavmishra4/M1-Segmentation
- M2 PINN growth model: https://github.com/arnavmishra4/M2_PINN

Research use only — not medical advice. M1 trained on BraTS 2024 data. M2 adapted from Zhang et al., *Medical Image Analysis* 2025.
