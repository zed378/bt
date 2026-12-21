from __future__ import annotations

import logging
import os
import time
from pathlib import Path

from .config import Config
from .fallback_strategy import decide, indicators
from .llm_client import LLMClient
from .mt5_data import fetch_ohlcv
from .signal import Signal
from .signal_generator import SignalGenerator

logger = logging.getLogger(__name__)

HISTORY_CANDLES = 100
RECENT_CANDLES = 20


class CycleFallback:
    """Fallback yang memakai candle pada siklus saat ini (di-set tiap iterasi)."""

    def __init__(self, config: Config):
        self.config = config
        self.candles: list = []

    def __call__(self, ctx: dict) -> Signal:
        return decide(self.candles, self.config)


def build_market_context(cfg: Config, candles: list[dict]) -> dict:
    closes = [float(c["close"]) for c in candles]
    rsi, ma_fast, ma_slow = indicators(closes)
    return {
        "symbol": cfg.symbol,
        "timeframe": cfg.timeframe,
        "price": closes[-1] if closes else 0.0,
        "rsi": round(rsi, 2),
        "ma_fast": round(ma_fast, 5),
        "ma_slow": round(ma_slow, 5),
        "recent_candles": candles[-RECENT_CANDLES:],
    }


def build_llm_client(cfg: Config, api_key: str = "") -> LLMClient:
    if cfg.llm_backend == "ollama":
        return LLMClient(backend="ollama", host=cfg.ollama_host, model=cfg.llm_model)
    return LLMClient(
        backend="openai",
        api_url=cfg.llm_api_url,
        model=cfg.llm_model,
        api_key=api_key,
    )


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    config_path = Path(__file__).parent / "config.yaml"
    cfg = Config.load(str(config_path))

    llm_client = build_llm_client(cfg, api_key=os.environ.get("OPENAI_API_KEY", ""))
    cycle_fallback = CycleFallback(cfg)
    generator = SignalGenerator(cfg, llm_client, cycle_fallback)

    logger.info(
        "Bot mulai: %s %s | backend=%s model=%s | shared_folder=%s",
        cfg.symbol, cfg.timeframe, cfg.llm_backend, cfg.llm_model, generator.shared_folder,
    )

    try:
        while True:
            try:
                candles = fetch_ohlcv(cfg.symbol, cfg.timeframe, HISTORY_CANDLES)
                cycle_fallback.candles = candles
                context = build_market_context(cfg, candles)
                signal = generator.run_cycle(context)
                logger.info(
                    "Sinyal: %s (source=%s, conf=%.2f) — %s",
                    signal.signal, signal.source, signal.confidence, signal.reasoning,
                )
            except Exception:
                logger.exception("Siklus gagal")
            time.sleep(cfg.poll_interval_seconds)
    except KeyboardInterrupt:
        logger.info("Dihentikan oleh user")


if __name__ == "__main__":
    main()