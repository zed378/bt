import pytest

import python.mt5_data as mt5_data


class FakeMT5:
    def initialize(self):
        return True

    def last_error(self):
        return (0, "ok")

    def shutdown(self):
        pass

    def copy_rates_from_pos(self, symbol, timeframe, start_pos, count):
        assert symbol == "XAUUSD"
        assert timeframe == mt5_data.TIMEFRAME_MAP["M15"]
        assert start_pos == 0
        assert count == 3
        return [
            {"time": 1000 + i, "open": 2650.0 + i, "high": 2655.0 + i, "low": 2645.0 + i, "close": 2652.0 + i, "tick_volume": 100 + i}
            for i in range(count)
        ]


def test_fetch_ohlcv_returns_expected_fields(monkeypatch):
    monkeypatch.setattr(mt5_data, "mt5", FakeMT5())
    rates = mt5_data.fetch_ohlcv("XAUUSD", "M15", 3)
    assert len(rates) == 3
    assert set(rates[0].keys()) == {"time", "open", "high", "low", "close", "tick_volume"}
    assert rates[0]["close"] == 2652.0


def test_fetch_ohlcv_rejects_unknown_timeframe(monkeypatch):
    monkeypatch.setattr(mt5_data, "mt5", FakeMT5())
    with pytest.raises(ValueError):
        mt5_data.fetch_ohlcv("XAUUSD", "M7", 10)


def test_fetch_ohlcv_raises_when_rates_unavailable(monkeypatch):
    class FailingMT5(FakeMT5):
        def copy_rates_from_pos(self, symbol, timeframe, start_pos, count):
            return None

    monkeypatch.setattr(mt5_data, "mt5", FailingMT5())
    with pytest.raises(RuntimeError):
        mt5_data.fetch_ohlcv("XAUUSD", "M15", 10)