from __future__ import annotations

from .config import Config
from .signal import Signal

MIN_CANDLES = 50
RSI_PERIOD = 14
FAST_MA = 20
SLOW_MA = 50
RSI_OVERSOLD = 30.0
RSI_OVERBOUGHT = 70.0


def decide(candles: list[dict], config: Config) -> Signal:
    """Rule-based fallback: buy/sell on RSI extremes with MA trend confirmation."""
    if len(candles) < MIN_CANDLES:
        return _make_signal("hold", config, "insufficient candles")

    closes = [float(c["close"]) for c in candles]
    rsi = _rsi(closes, RSI_PERIOD)
    ma_fast = _sma(closes, FAST_MA)
    ma_slow = _sma(closes, SLOW_MA)

    if rsi < RSI_OVERSOLD and ma_fast > ma_slow:
        signal = "buy"
    elif rsi > RSI_OVERBOUGHT and ma_fast < ma_slow:
        signal = "sell"
    else:
        signal = "hold"

    reasoning = f"RSI({RSI_PERIOD})={rsi:.1f}, MA{FAST_MA}={ma_fast:.2f}, MA{SLOW_MA}={ma_slow:.2f}"
    return _make_signal(signal, config, reasoning)


def indicators(closes: list[float]) -> tuple[float, float, float]:
    """Return (RSI, fast MA, slow MA) untuk deret close yang diberikan."""
    return _rsi(closes, RSI_PERIOD), _sma(closes, FAST_MA), _sma(closes, SLOW_MA)


def _make_signal(signal: str, config: Config, reasoning: str) -> Signal:
    return Signal(
        signal=signal,
        confidence=0.5,
        stop_loss_pips=config.risk_sl_pips,
        take_profit_pips=config.risk_tp_pips,
        reasoning=reasoning,
        source="fallback",
    )


def _sma(values: list[float], period: int) -> float:
    window = values[-period:]
    return sum(window) / len(window)


def _rsi(closes: list[float], period: int) -> float:
    if len(closes) < period + 1:
        return 50.0
    gains: list[float] = []
    losses: list[float] = []
    for i in range(1, len(closes)):
        delta = closes[i] - closes[i - 1]
        gains.append(max(delta, 0.0))
        losses.append(max(-delta, 0.0))
    avg_gain = sum(gains[:period]) / period
    avg_loss = sum(losses[:period]) / period
    for g, l in zip(gains[period:], losses[period:]):
        avg_gain = (avg_gain * (period - 1) + g) / period
        avg_loss = (avg_loss * (period - 1) + l) / period
    if avg_loss == 0:
        return 100.0 if avg_gain > 0 else 50.0
    rs = avg_gain / avg_loss
    return 100.0 - 100.0 / (1.0 + rs)