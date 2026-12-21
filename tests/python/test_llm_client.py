import json

import httpx
import pytest

from python.llm_client import LLMClient, LLMError


class FakeResponse:
    def __init__(self, status_code=200, payload=None):
        self.status_code = status_code
        self._payload = payload

    def json(self):
        if self._payload is None:
            raise ValueError("no json body")
        return self._payload


def openai_response(content: str) -> FakeResponse:
    return FakeResponse(200, {"choices": [{"message": {"content": content}}]})


VALID_CONTENT = json.dumps(
    {
        "signal": "buy",
        "confidence": 0.75,
        "stop_loss_pips": 50,
        "take_profit_pips": 100,
        "reasoning": "RSI oversold with support nearby",
    }
)


def test_llm_client_parses_valid_response(monkeypatch):
    captured = {}

    def fake_post(url, **kwargs):
        captured["url"] = url
        captured["kwargs"] = kwargs
        return openai_response(VALID_CONTENT)

    monkeypatch.setattr(httpx, "post", fake_post)
    client = LLMClient(backend="openai", api_url="https://api.test/v1", model="gpt-4", api_key="sk-test")
    signal = client.analyze({"rsi": 25, "trend": "up"})
    assert signal.signal == "buy"
    assert 0 <= signal.confidence <= 1
    assert signal.stop_loss_pips == 50
    assert signal.take_profit_pips == 100
    assert signal.source == "llm"
    assert captured["url"].endswith("/chat/completions")


def test_llm_client_raises_on_invalid_json(monkeypatch):
    def fake_post(url, **kwargs):
        return openai_response("this is not json{{{")

    monkeypatch.setattr(httpx, "post", fake_post)
    client = LLMClient(backend="openai", api_url="https://api.test/v1", model="gpt-4")
    with pytest.raises(LLMError):
        client.analyze({"rsi": 25})


def test_llm_client_raises_on_non_200(monkeypatch):
    def fake_post(url, **kwargs):
        return FakeResponse(500, None)

    monkeypatch.setattr(httpx, "post", fake_post)
    client = LLMClient(backend="openai", api_url="https://api.test/v1", model="gpt-4")
    with pytest.raises(LLMError):
        client.analyze({"rsi": 25})


def test_llm_client_raises_on_network_error(monkeypatch):
    def fake_post(url, **kwargs):
        raise httpx.ConnectError("connection refused")

    monkeypatch.setattr(httpx, "post", fake_post)
    client = LLMClient(backend="ollama", host="http://localhost:11434", model="llama3")
    with pytest.raises(LLMError):
        client.analyze({"rsi": 25})


def test_llm_client_rejects_invalid_signal_value(monkeypatch):
    bad = json.dumps(
        {
            "signal": "maybe",
            "confidence": 0.5,
            "stop_loss_pips": 50,
            "take_profit_pips": 100,
            "reasoning": "x",
        }
    )

    def fake_post(url, **kwargs):
        return openai_response(bad)

    monkeypatch.setattr(httpx, "post", fake_post)
    client = LLMClient(backend="openai", api_url="https://api.test/v1", model="gpt-4")
    with pytest.raises(LLMError):
        client.analyze({"rsi": 25})


def test_llm_client_parses_fenced_json(monkeypatch):
    content = f"```json\n{VALID_CONTENT}\n```"

    def fake_post(url, **kwargs):
        return openai_response(content)

    monkeypatch.setattr(httpx, "post", fake_post)
    client = LLMClient(backend="openai", api_url="https://api.test/v1", model="gpt-4")
    signal = client.analyze({"rsi": 25})
    assert signal.signal == "buy"


def test_ollama_backend_calls_generate_endpoint(monkeypatch):
    captured = {}

    def fake_post(url, **kwargs):
        captured["url"] = url
        return FakeResponse(200, {"response": VALID_CONTENT})

    monkeypatch.setattr(httpx, "post", fake_post)
    client = LLMClient(backend="ollama", host="http://localhost:11434", model="llama3")
    signal = client.analyze({"rsi": 25})
    assert signal.signal == "buy"
    assert captured["url"].endswith("/api/generate")