# Notice Map (working name)

An **unofficial** tool for Savitribai Phule Pune University (SPPU) students. It does two things:

- **Your map.** Pick your course, pattern and semester to see which official circulars affect you, what changed, and which circular is the latest.
- **Forward check.** Paste a circular forwarded on WhatsApp to see whether it matches an official one, is an edited copy, or has been replaced by a newer circular.

It is not affiliated with SPPU. It reads only public circulars and stores no student data. It never calls a circular "fake" unless SPPU itself has said so. When a forward is missing from the official list, it says "not on the official list as of [time]".

Built for WeMakeDevs x AWS Builder Center **Winter Hacks 2026**. All work started on or after 17 Dec 2026.

**Live:** https://d1l1p4y28ssp54.cloudfront.net

## Why

SPPU publishes circulars as scanned PDFs, often in Marathi. Exam dates get
cancelled and moved, and students rely on WhatsApp forwards. On 21 Nov 2026 the
university itself declared a circular going around on social media fake.

## Architecture

```
SPPU public list
   |  EventBridge Scheduler (every 2 hours)
   v
Step Functions: list new -> read each PDF (Lambda) -> rebuild snapshot -> alert
   |                              |
   v                              v
  S3 (PDFs, extractions)     Claude Haiku 5.5 via OpenRouter
   |
   v
Lambda (API) <- API Gateway <- CloudFront -> S3 (web app)
```

Also used: CDK, SSM Parameter Store (encrypted model key), CloudWatch, X-Ray,
AWS Budgets.

**Bedrock:** the code supports it, but the Bedrock quotas on this new account
were zero and the support case was not answered in time, so the deployed app
calls the model through OpenRouter. Neptune Analytics is an optional switch in
the stack and is not enabled in the live deployment.

## Accuracy

Measured on 9 circulars labelled by hand from the page images
([details](eval/results.md)):

| Field | Correct |
|---|---|
| Circular number | 9/9 |
| Fake-circular warning | 9/9 |
| Which circulars it replaces or cites | 9/9 |
| Issue date | 7/9 |
| Individual changes (events) | 6 of 9 found; 15 extracted |

The model reports more changes than the labels list, so read the linked PDF
before acting.

## Known limits

- When a circular cites an earlier one, the change history can show an
  unrelated change as "replaced". Seen with 847/2026 citing 793/2026.
- None of the circulars on file names B.E.; university-wide ones still apply.
- A map takes about 10 seconds, mostly the AI writing the steps.
- Photo upload and email alerts are built but not tested end to end.

## Run it locally

You need Python 3.11+ with [uv](https://docs.astral.sh/uv/) and Node 22.

```powershell
cd backend; uv venv; uv pip install -e ".[dev]"; uvicorn local_api:app --port 8000
```

```powershell
cd web; npm ci; npm run dev
```

Open http://localhost:5173. Without AWS or a model key, the app uses the
hand-labelled circulars in `eval/gold/`.

## Deploy

```powershell
cd backend; python scripts/build_lambda.py; cd ../web; npm ci; npm run build
```

Store an OpenRouter key as the SecureString parameter
`/notice-map/openrouter-api-key`, then in `infra/` run
`npx cdk deploy -c ownerEmail=you@example.com`.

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
| `docs/` | Design decisions and AWS notes |

## AI tools used

- **Claude Code** (Anthropic) wrote code, tests, infrastructure and docs with
  me, and did the research for choosing the project.
- **Claude Haiku 5.5**, through OpenRouter, is the model inside the app.
