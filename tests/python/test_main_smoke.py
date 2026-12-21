from python.config import Config


def test_main_imports_without_error():
    from python.main import main

    assert callable(main)


def test_build_market_context_shape():
    from python.main import build_market_context

    candles = [
        {"time": i, "open": 100 + i * 0.1, "high": 101.0, "low": 99.0, "close": 100 + i * 0.1, "tick_volume": 1}
        for i in range(60)
    ]
    cfg = Config()
    ctx = build_market_context(cfg, candles)
    assert ctx["symbol"] == "XAUUSD"
    assert ctx["price"] == candles[-1]["close"]
    assert "rsi" in ctx
    assert "ma_fast" in ctx
    assert "ma_slow" in ctx
    assert len(ctx["recent_candles"]) == 20


def test_cycle_fallback_uses_current_candles():
    from python.fallback_strategy import decide
    from python.main import CycleFallback

    cfg = Config()
    fb = CycleFallback(cfg)
    closes = [100 + 0.5 * i for i in range(55)] + [127 - 3.0 * (k + 1) for k in range(5)]
    fb.candles = [
        {"time": i, "open": c, "high": c + 1, "low": c - 1, "close": c, "tick_volume": 100}
        for i, c in enumerate(closes)
    ]
    signal = fb({})
    assert signal.signal == "buy"
    assert signal.source == "fallback"