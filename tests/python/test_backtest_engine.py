from python.backtest_engine import BacktestEngine
from python.config import Config
from python.fallback_strategy import decide
from python.signal import Signal


def make_candles(closes, sl_low=None, tp_high=None):
    candles = []
    for i, c in enumerate(closes):
        low = sl_low if sl_low is not None and i >= 10 else c - 0.5
        high = tp_high if tp_high is not None and i >= 10 else c + 0.5
        candles.append({"time": i, "open": c, "high": high, "low": low, "close": c, "tick_volume": 100})
    return candles


def scripted_strategy(script: dict, sl_pips=50, tp_pips=100):
    """Strategy that returns signals from a fixed {candle_index: signal} map."""

    def strategy(history):
        i = len(history) - 1
        sig = script.get(i, "hold")
        return Signal(sig, 0.9, sl_pips, tp_pips, "test", "fallback")

    return strategy


def test_backtest_engine_returns_metrics():
    closes = [100 + 0.5 * i for i in range(55)] + [127 - 3.0 * (k + 1) for k in range(5)]
    candles = make_candles(closes)
    cfg = Config(pip_size=1.0, risk_lot_size=1.0)
    engine = BacktestEngine(cfg)
    metrics = engine.run(candles, lambda hist: decide(hist, cfg))
    for key in ("total_return", "win_rate", "profit_factor", "max_drawdown", "trade_count"):
        assert key in metrics
    assert 0 <= metrics["win_rate"] <= 1
    assert metrics["trade_count"] >= 0
    assert metrics["max_drawdown"] >= 0


def test_backtest_engine_counts_reversal_trades():
    candles = make_candles([100.0] * 100)
    strategy = scripted_strategy({10: "buy", 50: "sell"})
    metrics = BacktestEngine(Config(pip_size=1.0, risk_lot_size=1.0)).run(candles, strategy)
    # buy at 10 closed by reversal at 50 (pnl 0 on flat prices), then sell opened, closed at end
    assert metrics["trade_count"] == 2


def test_backtest_engine_sl_exit_is_loss():
    closes = [100.0] * 20
    # candle 10 = entry; candle 11 low=85 trips SL at 90 (sl_pips=10, pip=1.0)
    candles = make_candles(closes, sl_low=85.0)
    strategy = scripted_strategy({10: "buy"}, sl_pips=10, tp_pips=100)
    metrics = BacktestEngine(Config(pip_size=1.0, risk_lot_size=1.0)).run(candles, strategy)
    assert metrics["trade_count"] == 1
    assert metrics["win_rate"] == 0
    assert metrics["total_return"] < 0


def test_backtest_engine_tp_exit_is_win():
    closes = [100.0] * 20
    # candle 10 = entry at 100; candle 11 high=250 trips TP at 200 (tp_pips=100, pip=1.0)
    candles = make_candles(closes, tp_high=250.0)
    strategy = scripted_strategy({10: "buy"}, sl_pips=10, tp_pips=100)
    metrics = BacktestEngine(Config(pip_size=1.0, risk_lot_size=1.0)).run(candles, strategy)
    assert metrics["trade_count"] == 1
    assert metrics["win_rate"] == 1
    assert metrics["total_return"] > 0


def test_backtest_engine_no_trades():
    candles = make_candles([100.0] * 50)
    strategy = scripted_strategy({})
    metrics = BacktestEngine(Config(pip_size=1.0, risk_lot_size=1.0)).run(candles, strategy)
    assert metrics["trade_count"] == 0
    assert metrics["win_rate"] == 0
    assert metrics["profit_factor"] == 0
    assert metrics["total_return"] == 0