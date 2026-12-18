"""Stages 2 and 3 of the reasoning engine.

Stage 1 (``resolve``) has already produced the facts with code. Here:
  2. the planner model turns facts into short action lines, each citing fact IDs;
  3a. a separate red-team prompt flags lines that could mislead;
  3b. code re-checks every surviving line against the cited facts (``verify``).
Only lines that pass both checks reach the student.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from importlib import resources

from .llm import Models, parse_json_reply
from .resolve import CohortMap
from .verify import ActionLine, Rejection, verify_plan

_PROMPTS = resources.files("notice_map").joinpath("prompts")
PLAN_PROMPT = _PROMPTS.joinpath("plan.md").read_text("utf-8")
REDTEAM_PROMPT = _PROMPTS.joinpath("redteam.md").read_text("utf-8")


@dataclass
class PlanResult:
    accepted: list[ActionLine] = field(default_factory=list)
    rejected: list[Rejection] = field(default_factory=list)


def _lines(data: dict) -> list[ActionLine]:
    out = []
    for a in data.get("actions") or []:
        text = str(a.get("text") or "").strip()
        if text:
            out.append(ActionLine(text, [str(f) for f in a.get("fact_ids") or []]))
    return out


def plan_actions(models: Models, cmap: CohortMap) -> PlanResult:
    facts = cmap.facts()
    if not facts:
        return PlanResult()
    context = json.dumps(
        {"student": cmap.cohort.label(), "today": cmap.today.isoformat(), "facts": facts},
        ensure_ascii=False,
        indent=1,
    )
    lines = _lines(parse_json_reply(models.complete(PLAN_PROMPT, context)))

    review = json.dumps(
        {"facts": facts, "lines": [{"text": x.text, "fact_ids": x.fact_ids} for x in lines]},
        ensure_ascii=False,
        indent=1,
    )
    issues = parse_json_reply(models.complete(REDTEAM_PROMPT, review)).get("issues") or []
    flagged: dict[int, list[str]] = {}
    for issue in issues:
        try:
            idx = int(issue.get("index"))
        except (TypeError, ValueError):
            continue
        if 0 <= idx < len(lines):
            flagged.setdefault(idx, []).append(f"red-team: {issue.get('problem', 'flagged')}")

    result = PlanResult()
    survivors = []
    for i, line in enumerate(lines):
        if i in flagged:
            result.rejected.append(Rejection(line, flagged[i]))
        else:
            survivors.append(line)
    checked = verify_plan(survivors, facts)
    result.accepted = checked.accepted
    result.rejected += checked.rejected
    return result
