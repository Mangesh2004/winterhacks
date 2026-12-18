# Notice Map (working name)

An **unofficial** tool for Savitribai Phule Pune University (SPPU) students. It does two things:

- **Your map.** Pick your course, pattern and semester to see which official circulars affect you, what changed, and which circular is the latest.
- **Forward check.** Paste a circular forwarded on WhatsApp to see whether it matches an official one, is an edited copy, or has been replaced by a newer circular.

It is not affiliated with SPPU. It reads only public circulars and stores no student data. It never calls a circular "fake" unless SPPU itself has said so. When a forward is missing from the official list, it says "not on the official list as of [time]".

Built for WeMakeDevs x AWS Builder Center **Winter Hacks 2026**. All work started on or after 17 Dec 2026.

## Status

Work in progress. Architecture, setup and evaluation results will be added as each part lands.

## Repository layout

| Path | Contents |
|---|---|
| `backend/` | Python: data model, graph, reasoning checks, Lambda handlers, tests |
| `web/` | Web app |
| `infra/` | AWS CDK infrastructure as code |
| `eval/` | Hand-labelled circulars and the accuracy script |
| `docs/` | Design decisions |
