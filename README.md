# Bot Trading MT5 — Hybrid (Python Otak + MQL5 Otot)

Bot trading MetaTrader 5 dengan analisis LLM, fallback rule-based, dan backtest.

Arsitektur: Python menghasilkan sinyal (LLM → fallback) dan menulisnya ke
`signals.json` + `heartbeat.json` di folder **Common Files MT5**; Expert Advisor
MQL5 membaca sinyal dan mengeksekusi order dengan SL/TP. Jika Python mati,
EA punya fallback MQL5 sendiri (MA + RSI).

## Struktur

```
python/                  # sisi "otak"
  config.py              # loader konfigurasi
  config.yaml            # parameter (simbol, timeframe, LLM, risiko)
  mt5_data.py            # ambil data OHLCV dari MT5
  llm_client.py          # klien LLM (Ollama / OpenAI-compatible)
  fallback_strategy.py   # fallback RSI + MA
  signal_generator.py    # seleksi LLM/fallback, tulis signals.json
  backtest_engine.py     # backtest + metrik performa
  main.py                # entry point mode live
mql5/                    # sisi "otot"
  TradingBot.mq5         # Expert Advisor utama
  Include/               # header: signal, risk, executor, fallback, heartbeat
tests/python/            # pytest (29 test)
docs/superpowers/        # desain & rencana implementasi
```

## Setup

1. **Python**: `pip install -r python/requirements.txt`
   (library `MetaTrader5` hanya terinstal di Windows dengan MT5).
2. **Konfigurasi**: edit `python/config.yaml` — simbol, timeframe, backend LLM,
   dan **`shared_folder` harus mengarah ke folder Common Files MT5**, misal:
   `C:\Users\<user>\AppData\Roaming\MetaQuotes\Terminal\Common\Files`
3. **API key** (backend openai): set env var `OPENAI_API_KEY`. Jangan tulis
   key di file konfigurasi.
4. **EA**: salin folder `mql5/` ke `MQL5/Experts/` di data folder MT5
   (di MT5: File → Open Data Folder), lalu compile `TradingBot.mq5`
   dengan MetaEditor (F7). Pasang di chart simbol yang dikonfigurasi.

## Menjalankan

- **Backtest** (tanpa MT5 live): gunakan `python/backtest_engine.py` dengan
  data CSV/historis — lihat `tests/python/test_backtest_engine.py` untuk contoh.
- **Live**: `python -m python.main` (MT5 harus berjalan dan sudah login).
- **Test**: `python -m pytest tests/python/ -v`

## Fallback berlapis

1. LLM error/timeout/konfidensi rendah → fallback rule-based di Python.
2. Python mati (heartbeat > 30 dtk) → fallback MA+RSI di dalam EA MQL5.
3. Keduanya gagal → EA tidak buka posisi baru; SL/TP posisi lama tetap aktif.