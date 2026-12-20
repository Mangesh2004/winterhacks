"""Run model extraction over every downloaded circular (Bedrock or OpenRouter, see llm.py).

Usage (from backend/):
    python scripts/extract_backfill.py            # all circulars not yet extracted
    python scripts/extract_backfill.py --limit 5  # Phase 0 test on five circulars
    python scripts/extract_backfill.py --gold --limit 5  # only hand-labelled ones, to score

Writes ../data/extracted/<sha256>.json with both the validated circular and the
raw model reply, and prints token usage so cost can be tracked.
"""

import argparse
import json
import time
from pathlib import Path

from notice_map.extract import extract_circular
from notice_map.llm import make_models
from notice_map.render import render_pdf

ROOT = Path(__file__).resolve().parents[2]
RAW, OUT = ROOT / "data" / "raw", ROOT / "data" / "extracted"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--gold", action="store_true", help="only circulars in eval/gold")
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    manifest = json.loads((RAW / "manifest.json").read_text("utf-8"))
    todo = [m for m in manifest if not (OUT / f"{m['sha256']}.json").exists()]
    if args.gold:
        gold = {
            json.loads(p.read_text("utf-8"))["sha256"]
            for p in (ROOT / "eval" / "gold").glob("*.json")
        }
        todo = [m for m in todo if m["sha256"] in gold]
    if args.limit:
        todo = todo[: args.limit]
    models = make_models()
    failed = []
    for m in todo:
        pages = render_pdf((RAW / f"{m['sha256']}.pdf").read_bytes())
        for attempt in (1, 2, 3):
            try:
                circular, raw = extract_circular(
                    models,
                    pages,
                    source_url=m["url"],
                    sha256=m["sha256"],
                    official=True,
                    listing_title=m["title"],
                )
                break
            except (ValueError, OSError) as err:  # bad JSON, failed validation, network
                print(f"  attempt {attempt} failed for {m['title'][:50]}: {err}")
                time.sleep(3 * attempt)
        else:
            failed.append(m["title"])
            continue
        record = {"listing": m, "circular": circular.model_dump(mode="json"), "model_raw": raw}
        (OUT / f"{m['sha256']}.json").write_text(
            json.dumps(record, ensure_ascii=False, indent=2), "utf-8"
        )
        print(f"{circular.number or '-':>10}  {len(circular.events)} event(s)  {m['title'][:60]}")
    if failed:
        print(f"{len(failed)} failed: " + "; ".join(failed))
    u = models.usage
    print(
        f"calls={u.calls} input_tokens={u.input_tokens} "
        f"output_tokens={u.output_tokens} cost_usd={u.cost_usd:.4f}"
    )


if __name__ == "__main__":
    main()
