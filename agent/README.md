# NeuroBio agent API

NeuroBio reads a case handed over by the NeuroSight pipeline, states a hypothesis, searches the literature, and answers with citations. Every citation is checked: **it counts as grounded only if its ID was actually retrieved during that run.**

- **Model:** Gemini Flash in a LangGraph tool loop (at most 3 tool rounds, then a forced final answer). Falls back to other Flash models if the primary is overloaded.
- **Tools:** PubMed, ClinicalTrials.gov, Europe PMC, and a review library of 13 neuro-oncology review papers (2,215 passages, BM25 keyword search, no API calls).
- **Cases:** only the saved cases in `cases/` can be run (`ns-00421`, `gbm-001`, `halt-example`). Their module values are example values from a pipeline that is still in research. The endpoint cannot be used as a general chatbot.

## API
`POST /run` with `{"case": "ns-00421"}` returns a `text/event-stream` of trace events:
`start → thought → tool_call → tool_result … → final → stats → done` (or `halted` for the safety-gate case).

`GET /health` returns the model and the runs left today.

Limits: 3 runs per address per 10 minutes, 50 runs a day, 2 at a time. The halted case costs nothing and skips the limits.

## Run locally
```
cd agent
pip install -r requirements.txt python-dotenv
# put GOOGLE_API_KEY=... in agent/.env (gitignored)
uvicorn app:app --port 8000
```

## Deploy (Render, free)
The repo root has `render.yaml`. On Render: **New → Blueprint**, pick this repo, and enter `GOOGLE_API_KEY` when asked. The free instance sleeps after 15 minutes idle; the front page shows a recorded real run while it wakes.

Research use only. Not medical advice.
