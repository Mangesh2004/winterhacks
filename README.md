# Notice Map (working name)

An **unofficial** tool for Savitribai Phule Pune University (SPPU) students. It does two things:

- **Your map.** Pick your course, pattern and semester to see which official circulars affect you, what changed, and which circular is the latest.
- **Forward check.** Paste a circular forwarded on WhatsApp to see whether it matches an official one, is an edited copy, or has been replaced by a newer circular.

It is not affiliated with SPPU. It reads only public circulars and stores no student data. It never calls a circular "fake" unless SPPU itself has said so. When a forward is missing from the official list, it says "not on the official list as of [time]".

Built for WeMakeDevs x AWS Builder Center **Winter Hacks 2026**. All work started on or after 17 Dec 2026.

## Status

- **Working locally:** the map, the forward check, the graph view, and the
  pipeline code. It runs on 9 real circulars that were labelled by hand.
- **Not run yet:** extraction with Amazon Bedrock and the AWS deployment.
  The steps are in [docs/aws-todo.md](docs/aws-todo.md).

## Run it locally

You need Python 3.11+ with [uv](https://docs.astral.sh/uv/) and Node 22.

```powershell
cd backend; uv venv; uv pip install -e ".[dev]"; uvicorn local_api:app --port 8000
```

```powershell
cd web; npm ci; npm run dev
```

Open http://localhost:5173. Without AWS, the app uses the hand-labelled
circulars in `eval/gold/`.

Tests: `cd backend; pytest -q`. Infrastructure check: `cd infra; npx cdk synth`
(run `python scripts/build_lambda.py` in `backend/` first).

## How it works

See [docs/design-decisions.md](docs/design-decisions.md). In short:

1. **Code** works out the facts from a graph of circulars.
2. **AI** writes the "what to do" steps, citing those facts.
3. **A second AI pass and a code check** reject any step with a date or
   number not in the cited circulars.

## Repository layout

| Path | Contents |
|---|---|
| `backend/` | Python: data model, graph, reasoning checks, Lambda handlers, tests |
| `web/` | Web app |
| `infra/` | AWS CDK infrastructure as code |
| `eval/` | Hand-labelled circulars and the accuracy script |
| `docs/` | Design decisions and AWS setup steps |
