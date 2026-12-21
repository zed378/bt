from python.config import Config
from python.fallback_strategy import decide


def make_candles(closes):
    return [
        {"time": i, "open": c, "high": c + 1, "low": c - 1, "close": c, "tick_volume": 100}
        for i, c in enumerate(closes)
    ]


def uptrend_with_sharp_downturn():
    closes = [100 + 0.5 * i for i in range(55)]
    last = closes[-1]
    closes += [last - 3.0 * (k + 1) for k in range(5)]
    return closes


def downtrend_with_sharp_rally():
    closes = [200 - 0.5 * i for i in range(55)]
    last = closes[-1]
    closes += [last + 3.0 * (k + 1) for k in range(5)]
    return closes


def test_fallback_buy_when_rsi_oversold_and_uptrend():
    cfg = Config()
    signal = decide(make_candles(uptrend_with_sharp_downturn()), cfg)
    assert signal.signal == "buy"
    assert signal.source == "fallback"
    assert signal.stop_loss_pips == cfg.risk_sl_pips
    assert signal.take_profit_pips == cfg.risk_tp_pips


def test_fallback_sell_when_rsi_overbought_and_downtrend():
    cfg = Config()
    signal = decide(make_candles(downtrend_with_sharp_rally()), cfg)
    assert signal.signal == "sell"
    assert signal.source == "fallback"


def test_fallback_hold_when_neutral():
    cfg = Config()
    signal = decide(make_candles([100.0] * 60), cfg)
    assert signal.signal == "hold"


def test_fallback_hold_when_insufficient_candles():
    cfg = Config()
    signal = decide(make_candles([100.0 + i for i in range(10)]), cfg)
    assert signal.signal == "hold"
    assert signal.source == "fallback"