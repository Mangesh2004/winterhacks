"""AWS Lambda entry point for the HTTP API (API Gateway HTTP API, payload v2).

Circulars are read from one JSON snapshot in S3 that the ingest pipeline
writes after each run, cached for the life of the Lambda container.
"""

from __future__ import annotations

import base64
import json
import os
import time

from notice_map.api import dispatch
from notice_map.graph import CircularGraph
from notice_map.schema import Circular

BUCKET = os.environ.get("DATA_BUCKET", "")
SNAPSHOT_KEY = os.environ.get("SNAPSHOT_KEY", "graph/circulars.json")
CACHE_SECONDS = 300
USE_MODELS = os.environ.get("USE_BEDROCK", "1") == "1"


class S3Snapshot:
    def __init__(self) -> None:
        import boto3

        self.s3 = boto3.client("s3")
        self._graph: CircularGraph | None = None
        self._loaded_at = 0.0

    def graph(self) -> tuple[CircularGraph, str]:
        if self._graph is None or time.time() - self._loaded_at > CACHE_SECONDS:
            body = self.s3.get_object(Bucket=BUCKET, Key=SNAPSHOT_KEY)["Body"].read()
            circulars = [Circular.model_validate(c) for c in json.loads(body)["circulars"]]
            self._graph, self._loaded_at = CircularGraph(circulars), time.time()
        return self._graph, "extracted"


_source: S3Snapshot | None = None
_models = None


def handler(event, context):
    global _source, _models
    if _source is None:
        _source = S3Snapshot()
    if _models is None and USE_MODELS:
        from notice_map.llm import BedrockModels

        _models = BedrockModels()

    http = event.get("requestContext", {}).get("http", {})
    raw = event.get("body")
    if raw and event.get("isBase64Encoded"):
        raw = base64.b64decode(raw).decode("utf-8")
    try:
        body = json.loads(raw) if raw else None
    except json.JSONDecodeError:
        return _response(400, {"error": "Body must be JSON"})
    status, payload = dispatch(
        http.get("method", "GET"),
        event.get("rawPath", "/"),
        event.get("queryStringParameters") or {},
        body,
        _source,
        _models,
    )
    return _response(status, payload)


def _response(status: int, payload: dict) -> dict:
    return {
        "statusCode": status,
        "headers": {"content-type": "application/json"},
        "body": json.dumps(payload, ensure_ascii=False),
    }
