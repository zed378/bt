from python.config import Config


def test_config_loads_defaults():
    cfg = Config.load("python/config.yaml")
    assert cfg.symbol == "XAUUSD"
    assert cfg.timeframe == "M15"
    assert cfg.llm_backend in ("ollama", "openai")
    assert cfg.risk_lot_size > 0
    assert cfg.risk_sl_pips > 0
    assert cfg.risk_tp_pips > 0


def test_config_applies_defaults_for_missing_optional_fields(tmp_path):
    yaml_minimal = tmp_path / "minimal.yaml"
    yaml_minimal.write_text("symbol: EURUSD\n", encoding="utf-8")
    cfg = Config.load(str(yaml_minimal))
    assert cfg.symbol == "EURUSD"
    assert cfg.timeframe == "M15"
    assert cfg.poll_interval_seconds > 0
    assert cfg.signal_stale_seconds > 0