"""Run model extraction over every downloaded circular (Bedrock or OpenRouter, see llm.py).

Usage (from backend/):
    python scripts/extract_backfill.py            # all circulars not yet extracted
    python scripts/extract_backfill.py --limit 5  # Phase 0 test on five circulars

Writes ../data/extracted/<sha256>.json with both the validated circular and the
raw model reply, and prints token usage so cost can be tracked.
"""

import argparse
import json
from pathlib import Path

from notice_map.extract import extract_circular
from notice_map.llm import make_models
from notice_map.render import render_pdf

ROOT = Path(__file__).resolve().parents[2]
RAW, OUT = ROOT / "data" / "raw", ROOT / "data" / "extracted"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    manifest = json.loads((RAW / "manifest.json").read_text("utf-8"))
    todo = [m for m in manifest if not (OUT / f"{m['sha256']}.json").exists()]
    if args.limit:
        todo = todo[: args.limit]
    models = make_models()
    for m in todo:
        pages = render_pdf((RAW / f"{m['sha256']}.pdf").read_bytes())
        circular, raw = extract_circular(
            models, pages, source_url=m["url"], sha256=m["sha256"], official=True
        )
        record = {"listing": m, "circular": circular.model_dump(mode="json"), "model_raw": raw}
        (OUT / f"{m['sha256']}.json").write_text(
            json.dumps(record, ensure_ascii=False, indent=2), "utf-8"
        )
        print(f"{circular.number or '-':>10}  {len(circular.events)} event(s)  {m['title'][:60]}")
    u = models.usage
    print(
        f"calls={u.calls} input_tokens={u.input_tokens} "
        f"output_tokens={u.output_tokens} cost_usd={u.cost_usd:.4f}"
    )


if __name__ == "__main__":
    main()
