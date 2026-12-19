"""Lambda entry points for the ingest state machine (see notice_map/pipeline.py).

Alerts are sent only for SPPU's own fake-circular warnings. Other alerts need the
owner's approval and are not automated here.
"""

from __future__ import annotations

import os

from notice_map import pipeline
from notice_map.blobs import S3Blobs
from notice_map.ingest import SOURCES, fetch

BUCKET = os.environ.get("DATA_BUCKET", "")
OWNER_EMAIL = os.environ.get("OWNER_EMAIL", "")
LIST_URL = os.environ.get("LIST_URL", SOURCES["college_circulars_active"])


def list_new(event, context):
    html = fetch(LIST_URL).decode("utf-8", errors="replace")
    return pipeline.list_new(S3Blobs(BUCKET), html, LIST_URL)


def process_one(event, context):
    from notice_map.llm import BedrockModels

    models = BedrockModels()
    result = pipeline.process_one(S3Blobs(BUCKET), models, event, fetch)
    result["usage"] = vars(models.usage)
    return result


def snapshot(event, context):
    result = pipeline.snapshot(S3Blobs(BUCKET))
    graph_id = os.environ.get("NEPTUNE_GRAPH_ID")
    if graph_id:
        from notice_map.graph import CircularGraph
        from notice_map.neptune import sync

        blobs = S3Blobs(BUCKET)
        result["neptune"] = sync(CircularGraph(pipeline.load_extracted(blobs)), graph_id)
    return result


def alert(event, context):
    warnings = event.get("new_fake_warnings", [])
    if not warnings or not OWNER_EMAIL:
        return {"sent": 0}
    import boto3

    body = "\n\n".join(f"{w['description']}\nSource: {w['source_url']}" for w in warnings)
    boto3.client("ses").send_email(
        Source=OWNER_EMAIL,
        Destination={"ToAddresses": [OWNER_EMAIL]},
        Message={
            "Subject": {"Data": f"Notice Map: SPPU fake-circular warning ({len(warnings)})"},
            "Body": {"Text": {"Data": body}},
        },
    )
    pipeline.mark_alerted(S3Blobs(BUCKET), [w["fact_id"] for w in warnings])
    return {"sent": len(warnings)}
