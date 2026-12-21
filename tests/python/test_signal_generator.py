import json

from python.config import Config
from python.llm_client import LLMError
from python.signal import Signal
from python.signal_generator import SignalGenerator


class FakeLLM:
    def __init__(self, signal=None, error=None):
        self.signal = signal
        self.error = error

    def analyze(self, ctx):
        if self.error is not None:
            raise self.error
        return self.signal


def llm_buy(confidence=0.8):
    return Signal("buy", confidence, 50, 100, "RSI oversold", "llm")


def fallback_hold(ctx=None):
    return Signal("hold", 0.5, 50, 100, "neutral", "fallback")


CTX = {"price": 2650.5, "rsi": 25, "candles": []}


def make_gen(tmp_path, llm, fallback=None):
    cfg = Config()
    return SignalGenerator(cfg, llm, fallback or fallback_hold, shared_folder=str(tmp_path))


def read_signals(tmp_path):
    return json.loads((tmp_path / "signals.json").read_text(encoding="utf-8"))


def test_signal_generator_writes_signals_json(tmp_path):
    gen = make_gen(tmp_path, FakeLLM(signal=llm_buy()))
    signal = gen.run_cycle(CTX)
    data = read_signals(tmp_path)
    assert data["signal"] == "buy"
    assert data["source"] == "llm"
    assert data["price"] == 2650.5
    assert data["confidence"] == 0.8
    assert "timestamp" in data
    assert isinstance(data["timestamp_unix"], int)
    assert signal.source == "llm"


def test_signal_generator_falls_back_when_llm_errors(tmp_path):
    gen = make_gen(tmp_path, FakeLLM(error=LLMError("timeout")))
    signal = gen.run_cycle(CTX)
    data = read_signals(tmp_path)
    assert data["source"] == "fallback"
    assert signal.source == "fallback"


def test_signal_generator_falls_back_when_confidence_low(tmp_path):
    gen = make_gen(tmp_path, FakeLLM(signal=llm_buy(confidence=0.3)))
    signal = gen.run_cycle(CTX)
    assert signal.source == "fallback"


def test_signal_generator_writes_heartbeat(tmp_path):
    gen = make_gen(tmp_path, FakeLLM(signal=llm_buy()))
    gen.run_cycle(CTX)
    hb = json.loads((tmp_path / "heartbeat.json").read_text(encoding="utf-8"))
    assert hb["status"] == "ok"
    assert "last_seen" in hb
    assert isinstance(hb["last_seen_unix"], int)


def test_signals_json_contains_sl_tp_prices_for_buy(tmp_path):
    gen = make_gen(tmp_path, FakeLLM(signal=llm_buy()))
    gen.run_cycle(CTX)
    data = read_signals(tmp_path)
    # pip_size default 0.1: SL = 2650.5 - 50*0.1 = 2645.5, TP = 2650.5 + 100*0.1 = 2660.5
    assert data["stop_loss"] == 2645.5
    assert data["take_profit"] == 2660.5