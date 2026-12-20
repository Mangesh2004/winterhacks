import pytest

from notice_map import llm
from notice_map.llm import OpenRouterModels, make_models


def test_openrouter_body_sends_images_as_data_urls():
    m = OpenRouterModels(api_key="test", model="amazon/nova-lite-v1")
    body = m.request_body("sys", "read this", [b"\x89PNG"])
    assert body["model"] == "amazon/nova-lite-v1" and body["temperature"] == 0
    system, user = body["messages"]
    assert system == {"role": "system", "content": "sys"}
    assert user["content"][0] == {"type": "text", "text": "read this"}
    assert user["content"][1]["image_url"]["url"].startswith("data:image/png;base64,")


def test_openrouter_usage_tracks_tokens_and_cost():
    m = OpenRouterModels(api_key="test")
    m.record({"prompt_tokens": 1200, "completion_tokens": 300, "cost": 0.0002})
    m.record({"prompt_tokens": 800, "completion_tokens": 100, "cost": 0.0001})
    u = m.usage
    assert (u.calls, u.input_tokens, u.output_tokens) == (2, 2000, 400)
    assert u.cost_usd == pytest.approx(0.0003)


def test_make_models_picks_provider_from_environment(monkeypatch):
    monkeypatch.delenv("MODEL_PROVIDER", raising=False)
    monkeypatch.setenv("OPENROUTER_API_KEY", "test")
    assert isinstance(make_models(), OpenRouterModels)
    monkeypatch.setenv("MODEL_PROVIDER", "nope")
    with pytest.raises(ValueError):
        make_models()


def test_make_models_defaults_to_bedrock_without_a_key(monkeypatch):
    monkeypatch.delenv("MODEL_PROVIDER", raising=False)
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    made = []
    monkeypatch.setattr(llm, "BedrockModels", lambda: made.append(1) or "bedrock")
    assert make_models() == "bedrock" and made
