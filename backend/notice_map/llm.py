"""Model access behind one small interface.

``BedrockModels`` calls Amazon Bedrock (Nova for text and vision, Titan for
embeddings) in us-east-1, in-Region, with no cross-Region inference profile.
``FakeModels`` returns scripted replies so tests and local development run
without AWS.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from typing import Protocol

DEFAULT_REGION = os.environ.get("BEDROCK_REGION", "us-east-1")
TEXT_MODEL = os.environ.get("TEXT_MODEL_ID", "amazon.nova-lite-v1:0")
VISION_MODEL = os.environ.get("VISION_MODEL_ID", "amazon.nova-lite-v1:0")
EMBED_MODEL = os.environ.get("EMBED_MODEL_ID", "amazon.titan-embed-text-v2:0")
EMBED_DIMENSIONS = 512


@dataclass
class Usage:
    input_tokens: int = 0
    output_tokens: int = 0
    calls: int = 0

    def add(self, other: dict) -> None:
        self.input_tokens += other.get("inputTokens", 0)
        self.output_tokens += other.get("outputTokens", 0)
        self.calls += 1


class Models(Protocol):
    usage: Usage

    def complete(self, system: str, text: str, images: list[bytes] | None = None) -> str: ...

    def embed(self, text: str) -> list[float]: ...


class BedrockModels:
    def __init__(self, region: str = DEFAULT_REGION) -> None:
        import boto3  # imported here so tests never need AWS credentials

        self.client = boto3.client("bedrock-runtime", region_name=region)
        self.usage = Usage()

    def complete(self, system: str, text: str, images: list[bytes] | None = None) -> str:
        content: list[dict] = [{"text": text}]
        for png in images or []:
            content.append({"image": {"format": "png", "source": {"bytes": png}}})
        response = self.client.converse(
            modelId=VISION_MODEL if images else TEXT_MODEL,
            system=[{"text": system}],
            messages=[{"role": "user", "content": content}],
            inferenceConfig={"maxTokens": 2000, "temperature": 0},
        )
        self.usage.add(response.get("usage", {}))
        return response["output"]["message"]["content"][0]["text"]

    def embed(self, text: str) -> list[float]:
        body = json.dumps(
            {"inputText": text[:8000], "dimensions": EMBED_DIMENSIONS, "normalize": True}
        )
        response = self.client.invoke_model(modelId=EMBED_MODEL, body=body)
        self.usage.calls += 1
        return json.loads(response["body"].read())["embedding"]


@dataclass
class FakeModels:
    """Scripted replies for tests: each call pops the next reply."""

    replies: list[str] = field(default_factory=list)
    usage: Usage = field(default_factory=Usage)
    prompts: list[tuple[str, str]] = field(default_factory=list)

    def complete(self, system: str, text: str, images: list[bytes] | None = None) -> str:
        self.prompts.append((system, text))
        self.usage.calls += 1
        return self.replies.pop(0)

    def embed(self, text: str) -> list[float]:
        # Deterministic bag-of-characters vector, good enough for local ranking.
        vec = [0.0] * 64
        for ch in text.lower():
            vec[ord(ch) % 64] += 1.0
        norm = sum(v * v for v in vec) ** 0.5 or 1.0
        return [v / norm for v in vec]


def parse_json_reply(reply: str) -> dict:
    """Models sometimes wrap JSON in prose or code fences; take the outermost object."""
    start, end = reply.find("{"), reply.rfind("}")
    if start == -1 or end <= start:
        raise ValueError("model reply contained no JSON object")
    return json.loads(reply[start : end + 1])
