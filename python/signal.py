from __future__ import annotations

from dataclasses import dataclass

VALID_SIGNALS = ("buy", "sell", "hold")


@dataclass(frozen=True)
class Signal:
    signal: str
    confidence: float
    stop_loss_pips: float
    take_profit_pips: float
    reasoning: str
    source: str