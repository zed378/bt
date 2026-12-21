from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import yaml

_DEFAULTS: dict = {
    "symbol": "XAUUSD",
    "timeframe": "M15",
    "llm_backend": "openai",
    "llm_model": "gpt-4o-mini",
    "llm_api_url": "https://api.openai.com/v1",
    "ollama_host": "http://localhost:11434",
    "risk_lot_size": 0.01,
    "risk_sl_pips": 50,
    "risk_tp_pips": 100,
    "risk_max_positions": 1,
    "signal_stale_seconds": 120,
    "poll_interval_seconds": 15,
    "shared_folder": "./shared",
    "llm_min_confidence": 0.6,
    "pip_size": 0.1,
}


@dataclass(frozen=True)
class Config:
    symbol: str = "XAUUSD"
    timeframe: str = "M15"
    llm_backend: str = "openai"
    llm_model: str = "gpt-4o-mini"
    llm_api_url: str = "https://api.openai.com/v1"
    ollama_host: str = "http://localhost:11434"
    risk_lot_size: float = 0.01
    risk_sl_pips: float = 50
    risk_tp_pips: float = 100
    risk_max_positions: int = 1
    signal_stale_seconds: int = 120
    poll_interval_seconds: int = 15
    shared_folder: str = "./shared"
    llm_min_confidence: float = 0.6
    pip_size: float = 0.1

    @classmethod
    def load(cls, path: str) -> "Config":
        raw = _DEFAULTS.copy()
        p = Path(path)
        if p.exists():
            with open(p, encoding="utf-8") as f:
                loaded = yaml.safe_load(f) or {}
            raw.update(loaded)
        return cls(**raw)