# AWS steps for when you are back at the laptop

Everything below needs your AWS account. Nothing has been created yet.
Budget: $25 credits. Expected total spend: about $5–15 if Neptune is on for
2 days only (see step 7).

## 1. Account safety (10 min)

1. Sign in to the AWS console as root once, turn on MFA, then create an IAM
   Identity Center (or IAM) admin user for daily work. Do not use root keys.
2. Region: **us-east-1** for everything (Nova Lite and Titan are there).
3. Billing → Credits: confirm the $25 credit shows and which services it covers.
4. Billing → Budgets is created by the stack (step 5), but turn on
   "Free Tier usage alerts" now as well.

## 2. Bedrock model access (5 min)

Bedrock → Model access → request **Amazon Nova Lite** and **Titan Text
Embeddings V2** (both Amazon models: approval is instant). Stay in us-east-1;
do not use cross-Region inference profiles.

## 3. Local credentials

AWS CLI 2.32 or newer can reuse your browser console login (no access keys):

```powershell
winget upgrade Amazon.AWSCLI
```

```powershell
aws login --profile noticemap
```

```powershell
aws sts get-caller-identity --profile noticemap
```

Then set `$env:AWS_PROFILE = "noticemap"` in each terminal you use. Python needs
`botocore[crt]` for this login (included in the dev extras).

A brand-new account may first show "Your account is currently being verified"
on Bedrock calls; it usually clears within 2 hours.

## 4. Phase 0: test extraction on 5 real circulars (cost: a few cents)

```powershell
cd backend; python scripts/extract_backfill.py --limit 5
```

```powershell
python ../eval/run_eval.py
```

Check `eval/results.md`. If circular numbers or dates are wrong often, fix the
prompt (`notice_map/prompts/extract.md`) before running all 29. Then run
without `--limit`. Spot-check the 9 answer-key files in `eval/gold/` first:
they were labelled by Claude from the page images.

## 5. Deploy the stack (15 min)

One-time: verify your email in SES (SES → Identities → Create identity →
Email) so fake-circular alerts can be sent to you.

```powershell
cd backend; python scripts/build_lambda.py
```

```powershell
cd ../infra; npx cdk bootstrap
```

```powershell
npx cdk deploy -c ownerEmail=YOUR_EMAIL
```

Outputs: `ApiUrl`, `DataBucket`, `IngestStateMachine`.

## 6. Load the backfill and start the schedule

1. Upload what Phase 0 produced so the first run doesn't redo it:
   `aws s3 sync ../data/extracted s3://<DataBucket>/extracted/`
2. Step Functions → Ingest → Start execution with `{}`. It lists SPPU's page,
   processes only new circulars (max 10 a run), rebuilds the snapshot.
3. The schedule then runs every 2 hours on its own.
4. `curl <ApiUrl>/api/health` should return `{"ok": true}`.

## 7. Neptune Analytics (demo window only)

Neptune Analytics is billed per hour while the graph exists (minimum 16 m-NCU).
**Check the current price on the pricing page before turning it on.** Plan:
turn it on the day you record the demo, turn it off right after.

```powershell
npx cdk deploy -c ownerEmail=YOUR_EMAIL -c neptune=true
```

Then start the Ingest state machine once so the snapshot step copies the graph
into Neptune. Open the graph in Neptune → Notebooks / Graph Explorer for the
video. Afterwards:

```powershell
npx cdk deploy -c ownerEmail=YOUR_EMAIL -c neptune=false
```

The Neptune sync code (`notice_map/neptune.py`) has not run against a real
graph yet. Try it with the 5 Phase 0 circulars first.

## 8. Host the web app on Amplify (10 min)

Amplify → New app → Host web app → GitHub → this repo, branch `main`,
app root `web`. Build settings: `npm ci` then `npm run build`, output `dist`.
Environment variable: `VITE_API_BASE` = the `ApiUrl` output.

## 9. Keep it running about 15 days after submission

- Schedule, Lambda, S3, API Gateway, Bedrock: pennies a day at demo traffic.
- Neptune: off (step 7).
- Watch the budget emails ($5 / $10 / $20).
- To shut everything down: `npx cdk destroy` and delete the Amplify app.
