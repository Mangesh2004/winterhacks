"""Model access behind one small interface.

``BedrockModels`` calls Amazon Bedrock (Nova for text and vision, Titan for
embeddings) in us-east-1, in-Region, with no cross-Region inference profile.
``OpenRouterModels`` calls a vision model through OpenRouter (default Claude
Haiku 5.5, which read the Marathi scans far better than Nova Lite in our test),
for accounts whose Bedrock quotas are still zero.
``FakeModels`` returns scripted replies so tests and local development run
without AWS.

``make_models()`` picks one from the environment: ``MODEL_PROVIDER`` is
``bedrock`` or ``openrouter``; when unset, OpenRouter is used if
``OPENROUTER_API_KEY`` is set, otherwise Bedrock.
"""

from __future__ import annotations

import base64
import json
import os
import urllib.request
from dataclasses import dataclass, field
from typing import Protocol

DEFAULT_REGION = os.environ.get("BEDROCK_REGION", "us-east-1")
TEXT_MODEL = os.environ.get("TEXT_MODEL_ID", "amazon.nova-lite-v1:0")
VISION_MODEL = os.environ.get("VISION_MODEL_ID", "amazon.nova-lite-v1:0")
EMBED_MODEL = os.environ.get("EMBED_MODEL_ID", "amazon.titan-embed-text-v2:0")
EMBED_DIMENSIONS = 512
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
OPENROUTER_MODEL = os.environ.get("OPENROUTER_MODEL", "anthropic/claude-haiku-5.5")


@dataclass
class Usage:
    input_tokens: int = 0
    output_tokens: int = 0
    calls: int = 0
    cost_usd: float = 0.0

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


class OpenRouterModels:
    """OpenAI-compatible chat completions on OpenRouter, with images as data URLs."""

    def __init__(self, api_key: str | None = None, model: str = OPENROUTER_MODEL) -> None:
        self.api_key = api_key or os.environ["OPENROUTER_API_KEY"]
        self.model = model
        self.usage = Usage()

    def request_body(self, system: str, text: str, images: list[bytes] | None) -> dict:
        content: list[dict] = [{"type": "text", "text": text}]
        for png in images or []:
            url = "data:image/png;base64," + base64.b64encode(png).decode("ascii")
            content.append({"type": "image_url", "image_url": {"url": url}})
        return {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": content},
            ],
            "max_tokens": 4000,
            "temperature": 0,
            "usage": {"include": True},
        }

    def complete(self, system: str, text: str, images: list[bytes] | None = None) -> str:
        req = urllib.request.Request(
            OPENROUTER_URL,
            data=json.dumps(self.request_body(system, text, images)).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
                "X-Title": "Notice Map (unofficial)",
            },
        )
        with urllib.request.urlopen(req, timeout=120) as resp:
            data = json.loads(resp.read())
        if "error" in data:
            raise RuntimeError(f"OpenRouter error: {data['error']}")
        self.record(data.get("usage") or {})
        return data["choices"][0]["message"]["content"]

    def record(self, usage: dict) -> None:
        self.usage.add(
            {
                "inputTokens": usage.get("prompt_tokens", 0),
                "outputTokens": usage.get("completion_tokens", 0),
            }
        )
        self.usage.cost_usd += float(usage.get("cost") or 0)

    def embed(self, text: str) -> list[float]:
        raise NotImplementedError("Embeddings are not used; matching is done in code.")


def _openrouter_key() -> str:
    """From OPENROUTER_API_KEY, or on AWS from an encrypted SSM parameter."""
    if key := os.environ.get("OPENROUTER_API_KEY"):
        return key
    name = os.environ["OPENROUTER_KEY_PARAM"]
    import boto3

    ssm = boto3.client("ssm")
    return ssm.get_parameter(Name=name, WithDecryption=True)["Parameter"]["Value"]


def make_models() -> Models:
    provider = os.environ.get("MODEL_PROVIDER") or (
        "openrouter" if os.environ.get("OPENROUTER_API_KEY") else "bedrock"
    )
    if provider == "openrouter":
        return OpenRouterModels(api_key=_openrouter_key())
    if provider == "bedrock":
        return BedrockModels()
    raise ValueError(f"Unknown MODEL_PROVIDER {provider!r}")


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
