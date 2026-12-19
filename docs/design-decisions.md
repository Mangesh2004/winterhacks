# Design decisions

Short notes on choices a judge or reviewer is likely to ask about.

## Code decides facts; the model only reads and writes

- **Stage 1, code:** builds the map. Which circular is current, what replaced
  what, and where two circulars disagree are worked out from the graph
  (SUPERSEDES / CITES / UPDATES edges), not by a model.
- **Stage 2, AI planner:** turns those facts into at most six "what to do"
  lines. Each line must cite fact ids.
- **Stage 3, AI red-team plus a code check:** the red-team flags problems.
  `verify.py` then rejects any line that:
  - cites nothing, or cites a fact id that doesn't exist;
  - contains a date or circular number missing from the facts it cites;
  - says "fake" without citing an SPPU fake-circular warning.

Why: a wrong exam date is worse than no answer. The model is used where it is
strong (reading scanned Marathi PDFs, plain wording) and checked where it is weak.

## Grouping events by links, not by topic

The first version grouped events by (topic, session). On real data this let
circular 793 (the 23 Oct exams moved to 1 Nov) look like it replaced every
other winter-2026 exam event.

An event now only updates another when all of these hold:

- same topic, compatible sessions, overlapping courses;
- the newer circular cites or supersedes the older one, **or** the newer
  event's old date is the older event's date.

Groups are connected components of those UPDATES links.

## "Current" means the latest issue day

Serial numbers are not reliable within a day. Two circulars from the same day
that give different new dates are shown as a **conflict**, never silently
resolved.

## Never say "fake" on our own

A forward that isn't on the list may be new, or college-level. The verdicts are:

- **match / edited / outdated:** compared against an official circular.
- **not found:** with the message that this does not prove it is fake.
- **needs confirmation:** when the circular number was hard to read.

"Edited" counts only dates and actions. Subject wording is ignored, because
genuine forwards are often retyped or translated.

## Alerts

- **Automatic:** only for SPPU's own fake-circular warnings, sent once each.
- **Needs approval:** a contradiction alert needs high confidence plus the
  owner's approval.
- **Never:** "not found" never triggers an alert.

## AWS: what each service does

| Service | Job |
|---|---|
| S3 (versioned) | Original PDFs byte for byte (audit), extractions, graph snapshot |
| Lambda (Python 3.12) | API, and one function per pipeline step |
| Step Functions | List → process each new PDF (2 at a time, retries) → snapshot → alert |
| EventBridge Scheduler | Runs the pipeline every 2 hours |
| Bedrock Nova Lite | Reads scanned circular images; planner and red-team |
| Bedrock Titan Embeddings | Matching forwards to circulars by meaning (stretch) |
| Neptune Analytics | Same graph for multi-hop queries and Graph Explorer (demo window only) |
| API Gateway HTTP API | Public API with throttling (5 req/s) to cap model spend |
| Amplify Hosting | Web app |
| SES | Fake-warning email to the owner |
| CloudWatch + X-Ray | Logs (14 days) and traces |
| Budgets | Emails at $5, $10, $20 |

**Not used, on purpose:**

- Cognito: there are no accounts and no student data.
- OpenSearch, Kendra, SageMaker: too costly for $25.
- Claude on Bedrock: credits may not cover Marketplace models.
- A VPC: Neptune Analytics is reached over IAM-authenticated public access.

## Data and privacy

- Reads only SPPU's public circular list.
- Stores no student data. The course picker isn't saved.
- Polite crawling: one request at a time, a 2-second delay, an honest User-Agent.
- At most 10 new PDFs per run.
- Unofficial, with no SPPU branding.
