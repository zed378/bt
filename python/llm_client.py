from __future__ import annotations

import json
import re

import httpx

from .signal import VALID_SIGNALS, Signal


class LLMError(Exception):
    pass


SYSTEM_PROMPT = (
    "You are a trading signal analyzer. Given market context, respond ONLY with "
    'JSON: {"signal": "buy"|"sell"|"hold", "confidence": 0.0-1.0, '
    '"stop_loss_pips": number, "take_profit_pips": number, "reasoning": string}. '
    "stop_loss_pips and take_profit_pips must be positive numbers."
)

_FENCE_RE = re.compile(r"```(?:json)?\s*(.*?)\s*```", re.DOTALL)


class LLMClient:
    def __init__(
        self,
        backend: str,
        *,
        api_url: str = "",
        model: str = "",
        host: str = "",
        api_key: str = "",
        timeout: float = 30.0,
    ):
        if backend not in ("ollama", "openai"):
            raise ValueError(f"Unknown backend: {backend}")
        self.backend = backend
        self.api_url = api_url.rstrip("/")
        self.model = model
        self.host = host.rstrip("/")
        self.api_key = api_key
        self.timeout = timeout

    def analyze(self, market_context: dict) -> Signal:
        if self.backend == "openai":
            return self._analyze_openai(market_context)
        return self._analyze_ollama(market_context)

    def _analyze_openai(self, ctx: dict) -> Signal:
        url = f"{self.api_url}/chat/completions"
        headers = {"Authorization": f"Bearer {self.api_key}"} if self.api_key else {}
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": json.dumps(ctx)},
            ],
            "temperature": 0.2,
        }
        data = self._post_json(url, payload, headers)
        try:
            content = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as e:
            raise LLMError(f"Unexpected OpenAI response shape: {e}") from e
        return self._parse_signal(content)

    def _analyze_ollama(self, ctx: dict) -> Signal:
        url = f"{self.host}/api/generate"
        payload = {
            "model": self.model,
            "prompt": f"{SYSTEM_PROMPT}\n\nMarket context:\n{json.dumps(ctx)}",
            "format": "json",
            "stream": False,
        }
        data = self._post_json(url, payload, {})
        try:
            text = data["response"]
        except (KeyError, TypeError) as e:
            raise LLMError(f"Unexpected Ollama response shape: {e}") from e
        return self._parse_signal(text)

    def _post_json(self, url: str, payload: dict, headers: dict) -> dict:
        try:
            resp = httpx.post(url, json=payload, headers=headers, timeout=self.timeout)
        except httpx.HTTPError as e:
            raise LLMError(f"LLM request failed: {e}") from e
        if resp.status_code != 200:
            raise LLMError(f"LLM returned status {resp.status_code}")
        try:
            return resp.json()
        except ValueError as e:
            raise LLMError(f"LLM returned non-JSON body: {e}") from e

    def _parse_signal(self, text: str) -> Signal:
        match = _FENCE_RE.search(text)
        cleaned = (match.group(1) if match else text).strip()
        try:
            obj = json.loads(cleaned)
        except json.JSONDecodeError as e:
            raise LLMError(f"LLM returned invalid JSON: {e}") from e
        if not isinstance(obj, dict):
            raise LLMError("LLM response is not a JSON object")

        sig = obj.get("signal")
        if sig not in VALID_SIGNALS:
            raise LLMError(f"Invalid signal value: {sig!r}")
        try:
            confidence = float(obj["confidence"])
            sl = float(obj["stop_loss_pips"])
            tp = float(obj["take_profit_pips"])
        except (KeyError, TypeError, ValueError) as e:
            raise LLMError(f"Missing or invalid numeric fields: {e}") from e
        if not 0.0 <= confidence <= 1.0:
            raise LLMError(f"Confidence out of range: {confidence}")
        if sl <= 0 or tp <= 0:
            raise LLMError("stop_loss_pips and take_profit_pips must be positive")

        return Signal(
            signal=sig,
            confidence=confidence,
            stop_loss_pips=sl,
            take_profit_pips=tp,
            reasoning=str(obj.get("reasoning", "")),
            source="llm",
        )