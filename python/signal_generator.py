from __future__ import annotations

import json
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from .config import Config
from .llm_client import LLMError
from .signal import Signal


class SignalGenerator:
    def __init__(
        self,
        config: Config,
        llm_client,
        fallback_fn: Callable[[dict], Signal],
        shared_folder: str | None = None,
    ):
        self.config = config
        self.llm_client = llm_client
        self.fallback_fn = fallback_fn
        self.shared_folder = Path(shared_folder or config.shared_folder)
        self.shared_folder.mkdir(parents=True, exist_ok=True)

    def run_cycle(self, market_context: dict) -> Signal:
        signal = self._decide(market_context)
        self._write_json(self.shared_folder / "signals.json", self._build_payload(signal, market_context))
        now = datetime.now(timezone.utc)
        self._write_json(
            self.shared_folder / "heartbeat.json",
            {
                "last_seen": _utc_now_iso(),
                "last_seen_unix": int(now.timestamp()),
                "status": "ok",
            },
        )
        return signal

    def _decide(self, market_context: dict) -> Signal:
        try:
            signal = self.llm_client.analyze(market_context)
        except LLMError:
            return self.fallback_fn(market_context)
        if signal.confidence < self.config.llm_min_confidence:
            return self.fallback_fn(market_context)
        return signal

    def _build_payload(self, signal: Signal, market_context: dict) -> dict:
        price = float(market_context.get("price", 0.0))
        pip = self.config.pip_size
        if signal.signal == "buy":
            sl_price = price - signal.stop_loss_pips * pip
            tp_price = price + signal.take_profit_pips * pip
        elif signal.signal == "sell":
            sl_price = price + signal.stop_loss_pips * pip
            tp_price = price - signal.take_profit_pips * pip
        else:
            sl_price = tp_price = price
        return {
            "symbol": self.config.symbol,
            "signal": signal.signal,
            "price": price,
            "stop_loss": round(sl_price, 5),
            "take_profit": round(tp_price, 5),
            "stop_loss_pips": signal.stop_loss_pips,
            "take_profit_pips": signal.take_profit_pips,
            "confidence": signal.confidence,
            "source": signal.source,
            "timestamp": _utc_now_iso(),
            "timestamp_unix": int(datetime.now(timezone.utc).timestamp()),
            "reasoning": signal.reasoning,
        }

    def _write_json(self, path: Path, payload: dict) -> None:
        fd, tmp = tempfile.mkstemp(dir=str(path.parent), suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(payload, f)
            os.replace(tmp, path)
        except BaseException:
            if os.path.exists(tmp):
                os.remove(tmp)
            raise


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()