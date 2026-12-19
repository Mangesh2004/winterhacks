"""Score the extractor's output against the hand-labelled answer key.

Run after scripts/extract_backfill.py (from backend/, with the venv active):
    python ../eval/run_eval.py

Reads eval/gold/*.json and data/extracted/<sha256>.json, writes eval/results.md.
Circulars that have a label but no extraction yet are listed, not scored.
"""

import json
from pathlib import Path

from notice_map.evaluate import report, score

ROOT = Path(__file__).resolve().parents[1]
GOLD, EXTRACTED = ROOT / "eval" / "gold", ROOT / "data" / "extracted"


def main() -> None:
    pairs, missing = [], []
    for path in sorted(GOLD.glob("*.json")):
        gold = json.loads(path.read_text("utf-8"))
        extracted = EXTRACTED / f"{gold['sha256']}.json"
        if not extracted.exists():
            missing.append(gold["title"])
            continue
        pairs.append((gold, json.loads(extracted.read_text("utf-8"))["circular"]))
    text = report(score(pairs))
    if missing:
        text += "\nNot yet extracted:\n" + "\n".join(f"- {t}" for t in missing) + "\n"
    (ROOT / "eval" / "results.md").write_text(text, "utf-8")
    print(text)


if __name__ == "__main__":
    main()
