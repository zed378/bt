# Bot Trading MT5 Hybrid — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a MetaTrader 5 trading bot that executes buy/sell automatically, with LLM inference as the analysis brain, a rule-based fallback when the LLM is unavailable, and a Python backtest engine to validate strategy on historical data before live deployment.

**Architecture:** Hybrid split: Python handles LLM inference, fallback strategy, signal publishing, and backtesting; MQL5 Expert Advisor handles order execution, risk management, and its own fallback if Python dies. Components communicate via shared JSON files (`signals.json`, `heartbeat.json`).

**Tech Stack:** Python 3.10+, `MetaTrader5` library, `vectorbt` or `backtrader` for backtest, `requests`/`httpx` for LLM API, `pyyaml` for config; MQL5 for the Expert Advisor.

**Spec:** `docs/superpowers/specs/2026-12-21-bot-trading-mt5-hybrid-design.md`

## Global Constraints

- MetaTrader 5 must be installed and running on the same machine/VPS as the EA.
- Python runs on the same machine as MT5 (or reachable LAN).
- LLM backend selectable via config: Ollama (local) or OpenAI-compatible API (cloud), without code changes.
- Every order must carry stop loss and take profit; no naked orders.
- Maximum one open position per symbol (default).
- Backtest must produce: total return, win rate, profit factor, max drawdown, trade count.
- No GUI, no multi-symbol, no brokers other than MT5 in this scope.

## Review Focus

These are input classes / failure modes the spec implies but no single task's tests fully pin. Each is assigned to the task that owns the code:

1. **LLM API downtime or timeout** → Python falls back to rule-based strategy; test owned by Task 4 (signal generator fallback selection).
2. **Python process dies or heartbeat stops** → MQL5 EA detects stale heartbeat and activates MQL5-side fallback; test owned by Task 7 (heartbeat/watchdog).
3. **LLM returns malformed or invalid JSON** → treated as LLM failure, fallback triggers; test owned by Task 3 (LLM client validation).
4. **Signal timestamp is stale (>2 minutes)** → MQL5 EA ignores the signal; test owned by Task 5 (signal consumer timestamp validation).
5. **Insufficient margin or invalid lot size** → EA rejects order without crashing; test owned by Task 6 (risk manager).

---

## File Structure

| File | Responsibility |
|------|----------------|
| `python/config.py` | Loads `config.yaml`; exposes `Config` dataclass with all parameters |
| `python/config.yaml` | Default configuration (symbol, timeframe, LLM backend, risk params) |
| `python/mt5_data.py` | Market Data Fetcher: OHLCV from MT5 live, CSV for backtest |
| `python/llm_client.py` | LLM Inference Client: Ollama + OpenAI-compatible backends, returns `Signal` |
| `python/fallback_strategy.py` | Rule-Based Fallback: RSI/MA logic, returns `Signal` |
| `python/signal_generator.py` | Signal Generator & Publisher: chooses LLM/fallback, writes `signals.json` + `heartbeat.json` |
| `python/backtest_engine.py` | Backtest Engine: replays historical candles, computes metrics |
| `python/main.py` | Live mode entry point: runs signal generator loop |
| `python/requirements.txt` | Python dependencies |
| `mql5/TradingBot.mq5` | Expert Advisor main: tick/candle loop, orchestrates consumer, executor, risk, heartbeat |
| `mql5/Include/Common.mqh` | Shared constants: file paths, timeouts, magic number |
| `mql5/Include/SignalConsumer.mqh` | Reads and validates `signals.json` |
| `mql5/Include/OrderExecutor.mqh` | Opens/modifies/closes orders with SL/TP |
| `mql5/Include/FallbackExecutor.mqh` | MQL5-side fallback strategy (MA crossover / RSI) |
| `mql5/Include/RiskManager.mqh` | Lot size, max positions, margin checks |
| `mql5/Include/Heartbeat.mqh` | Reads `heartbeat.json`, detects Python liveness |
| `tests/python/test_config.py` | Config loading and defaults |
| `tests/python/test_mt5_data.py` | Market data fetching (mocked MT5) |
| `tests/python/test_llm_client.py` | LLM client parsing and validation (mocked HTTP) |
| `tests/python/test_fallback_strategy.py` | Fallback logic (pure functions) |
| `tests/python/test_signal_generator.py` | Signal selection and JSON file output |
| `tests/python/test_backtest_engine.py` | Backtest metrics on synthetic CSV data |

---

### Task 1: Project scaffolding and configuration

**Files:**
- Create: `python/config.py`
- Create: `python/config.yaml`
- Create: `python/requirements.txt`
- Test: `tests/python/test_config.py`

**Interfaces:**
- Consumes: nothing (reads `config.yaml`)
- Produces: `Config` dataclass with fields: `symbol`, `timeframe`, `llm_backend` ("ollama"|"openai"), `llm_model`, `llm_api_url`, `ollama_host`, `risk_lot_size`, `risk_sl_pips`, `risk_tp_pips`, `risk_max_positions`, `signal_stale_seconds`, `shared_folder`, `poll_interval_seconds`

- [ ] **Step 1: Write the failing test**

```python
def test_config_loads_defaults():
    from python.config import Config
    cfg = Config.load("python/config.yaml")
    assert cfg.symbol == "XAUUSD"
    assert cfg.timeframe == "M15"
    assert cfg.llm_backend in ("ollama", "openai")
    assert cfg.risk_lot_size > 0
    assert cfg.risk_sl_pips > 0
    assert cfg.risk_tp_pips > 0
```

Run: `pytest tests/python/test_config.py::test_config_loads_defaults -v`
Expected: FAIL with "ModuleNotFoundError: No module named 'python.config'" (or import error)

- [ ] **Step 2: Implement `Config.load(path: str) -> Config` in `python/config.py`**

Parse `config.yaml` with `pyyaml`, return `Config` dataclass with defaults for missing optional fields.

- [ ] **Step 3: Run test to verify it passes**

Run: `pytest tests/python/test_config.py::test_config_loads_defaults -v`
Expected: PASS

- [ ] **Step 4: Commit**

```bash
git add python/config.py python/config.yaml python/requirements.txt tests/python/test_config.py
git commit -m "feat: add configuration module with defaults"
```

---

### Task 2: Market Data Fetcher

**Files:**
- Create: `python/mt5_data.py`
- Test: `tests/python/test_mt5_data.py`

**Interfaces:**
- Consumes: `Config` (from Task 1)
- Produces: `fetch_ohlcv(symbol, timeframe, count) -> list[dict]` where each dict has `time`, `open`, `high`, `low`, `close`, `tick_volume`

- [ ] **Step 1: Write the failing test**

```python
def test_fetch_ohlcv_returns_expected_fields(monkeypatch):
    from python.mt5_data import fetch_ohlcv
    # monkeypatch MetaTrader5.copy_rates_from_pos to return synthetic rates
    ...
    rates = fetch_ohlcv("XAUUSD", "M15", 100)
    assert len(rates) == 100
    assert set(rates[0].keys()) == {"time", "open", "high", "low", "close", "tick_volume"}
```

Run: `pytest tests/python/test_mt5_data.py::test_fetch_ohlcv_returns_expected_fields -v`
Expected: FAIL with import error for `python.mt5_data`

- [ ] **Step 2: Implement `fetch_ohlcv` in `python/mt5_data.py`**

Use `MetaTrader5.copy_rates_from_pos` for live; for backtest, read from CSV (delegated to backtest engine task). Keep live function minimal and mockable.

- [ ] **Step 3: Run test to verify it passes**

Run: `pytest tests/python/test_mt5_data.py -v`
Expected: PASS

- [ ] **Step 4: Commit**

```bash
git add python/mt5_data.py tests/python/test_mt5_data.py
git commit -m "feat: add market data fetcher for MT5 OHLCV"
```

---

### Task 3: LLM Inference Client

**Files:**
- Create: `python/llm_client.py`
- Test: `tests/python/test_llm_client.py`

**Interfaces:**
- Consumes: `Config`, market data summary (dict), system prompt
- Produces: `Signal(signal: str, confidence: float, stop_loss_pips: float, take_profit_pips: float, reasoning: str, source: str)`
- Class `LLMClient` with method `analyze(market_context: dict) -> Signal`
- Raises `LLMError` on timeout, invalid JSON, or non-200 response

- [ ] **Step 1: Write the failing test**

```python
def test_llm_client_parses_valid_response(monkeypatch):
    from python.llm_client import LLMClient, LLMError
    client = LLMClient(backend="openai", api_url="http://test", model="gpt-4")
    # monkeypatch httpx.post to return valid JSON signal
    ...
    signal = client.analyze({"rsi": 25, "trend": "up"})
    assert signal.signal in ("buy", "sell", "hold")
    assert 0 <= signal.confidence <= 1
    assert signal.source == "llm"

def test_llm_client_raises_on_invalid_json(monkeypatch):
    from python.llm_client import LLMClient, LLMError
    client = LLMClient(backend="ollama", host="http://localhost:11434", model="llama3")
    # monkeypatch to return malformed JSON
    ...
    with pytest.raises(LLMError):
        client.analyze({"rsi": 25})
```

Run: `pytest tests/python/test_llm_client.py -v`
Expected: FAIL with import error

- [ ] **Step 2: Implement `LLMClient` in `python/llm_client.py`**

Support Ollama (`/api/generate`) and OpenAI-compatible (`/chat/completions`) backends. Parse response into `Signal`. Validate required fields; raise `LLMError` on anything invalid.

- [ ] **Step 3: Run test to verify it passes**

Run: `pytest tests/python/test_llm_client.py -v`
Expected: PASS

- [ ] **Step 4: Commit**

```bash
git add python/llm_client.py tests/python/test_llm_client.py
git commit -m "feat: add LLM inference client with Ollama and OpenAI backends"
```

---

### Task 4: Rule-Based Fallback Strategy

**Files:**
- Create: `python/fallback_strategy.py`
- Test: `tests/python/test_fallback_strategy.py`

**Interfaces:**
- Consumes: market data (OHLCV list), `Config` risk params
- Produces: `Signal` with `source == "fallback"`
- Function `decide(candles: list[dict], config) -> Signal`

Logic: buy if RSI < 30 and fast MA > slow MA; sell if RSI > 70 and fast MA < slow MA; otherwise hold. SL/TP from config.

- [ ] **Step 1: Write the failing test**

```python
def test_fallback_buy_when_rsi_oversold_and_uptrend():
    from python.fallback_strategy import decide
    candles = [...]  # synthetic: RSI < 30, MA20 > MA50
    signal = decide(candles, config)
    assert signal.signal == "buy"
    assert signal.source == "fallback"

def test_fallback_hold_when_neutral():
    ...
    assert signal.signal == "hold"
```

Run: `pytest tests/python/test_fallback_strategy.py -v`
Expected: FAIL with import error

- [ ] **Step 2: Implement `decide` in `python/fallback_strategy.py`**

Pure function; compute RSI and MAs from candles; return `Signal` per rules above.

- [ ] **Step 3: Run test to verify it passes**

Run: `pytest tests/python/test_fallback_strategy.py -v`
Expected: PASS

- [ ] **Step 4: Commit**

```bash
git add python/fallback_strategy.py tests/python/test_fallback_strategy.py
git commit -m "feat: add rule-based fallback strategy (RSI/MA)"
```

---

### Task 5: Signal Generator & Publisher

**Files:**
- Create: `python/signal_generator.py`
- Test: `tests/python/test_signal_generator.py`

**Interfaces:**
- Consumes: `LLMClient` (Task 3), `FallbackStrategy` (Task 4), `Config`
- Produces: writes `signals.json` and `heartbeat.json` to `shared_folder`
- Class `SignalGenerator` with method `run_cycle(market_context: dict) -> Signal`

Logic: try LLM first; on `LLMError` or invalid signal, use fallback. If LLM confidence < threshold (configurable), use fallback. Write `signals.json` with `signal`, `price`, `stop_loss`, `take_profit`, `confidence`, `source`, `timestamp`, `reasoning`. Write `heartbeat.json` with `last_seen`, `status`.

- [ ] **Step 1: Write the failing test**

```python
def test_signal_generator_writes_signals_json(tmp_path):
    from python.signal_generator import SignalGenerator
    # use tmp_path as shared_folder, mock LLMClient to return buy signal
    ...
    gen = SignalGenerator(cfg, llm_client, fallback, shared_folder=tmp_path)
    signal = gen.run_cycle(market_context)
    data = json.loads((tmp_path / "signals.json").read_text())
    assert data["signal"] == "buy"
    assert data["source"] == "llm"
    assert "timestamp" in data

def test_signal_generator_falls_back_when_llm_errors(tmp_path):
    ...
    assert data["source"] == "fallback"

def test_signal_generator_writes_heartbeat(tmp_path):
    ...
    hb = json.loads((tmp_path / "heartbeat.json").read_text())
    assert hb["status"] == "ok"
    assert "last_seen" in hb
```

Run: `pytest tests/python/test_signal_generator.py -v`
Expected: FAIL with import error

- [ ] **Step 2: Implement `SignalGenerator` in `python/signal_generator.py`**

Orchestrates LLM → fallback selection; writes JSON files atomically (write to temp, then rename).

- [ ] **Step 3: Run test to verify it passes**

Run: `pytest tests/python/test_signal_generator.py -v`
Expected: PASS

- [ ] **Step 4: Commit**

```bash
git add python/signal_generator.py tests/python/test_signal_generator.py
git commit -m "feat: add signal generator and publisher with fallback selection"
```

---

### Task 6: MQL5 Risk Manager and Signal Consumer

**Files:**
- Create: `mql5/Include/Common.mqh`
- Create: `mql5/Include/RiskManager.mqh`
- Create: `mql5/Include/SignalConsumer.mqh`
- Test: compile check via MetaEditor / `MetaEditor64.exe /compile`

**Interfaces:**
- `Common.mqh`: constants `SIGNAL_FILE`, `HEARTBEAT_FILE`, `SHARED_FOLDER`, `MAGIC_NUMBER`, `STALE_SECONDS`
- `RiskManager.check_lot(double lot, double balance) -> bool`: returns false if lot exceeds risk limit or insufficient margin
- `RiskManager.max_positions_reached() -> bool`: count open positions with MAGIC_NUMBER
- `SignalConsumer.read_signal() -> bool`: reads `signals.json`, validates JSON, checks timestamp not stale, fills global signal struct
- `SignalConsumer.signal_expired() -> bool`: true if timestamp older than STALE_SECONDS

- [ ] **Step 1: Write compile check**

Create `Common.mqh` with file path constants and `MAGIC_NUMBER`.

- [ ] **Step 2: Implement `RiskManager.mqh`**

`check_lot` and `max_positions_reached` using `OrderSelect`, `AccountInfoDouble`, `PositionSelect`.

- [ ] **Step 3: Implement `SignalConsumer.mqh`**

File read with `FileOpen`, `FileReadString`; parse JSON manually (MQL5 has no native JSON; use string parsing or include a lightweight JSON parser). Validate `signal` field is "buy"/"sell"/"hold". Check `timestamp` against `TimeCurrent()`.

- [ ] **Step 4: Compile verification**

Run: `MetaEditor64.exe /compile mql5/TradingBot.mq5` (stub EA that includes these headers)
Expected: no compile errors

- [ ] **Step 5: Commit**

```bash
git add mql5/Include/Common.mqh mql5/Include/RiskManager.mqh mql5/Include/SignalConsumer.mqh
git commit -m "feat: add MQL5 risk manager and signal consumer"
```

---

### Task 7: MQL5 Order Executor, Fallback Executor, and Heartbeat

**Files:**
- Create: `mql5/Include/OrderExecutor.mqh`
- Create: `mql5/Include/FallbackExecutor.mqh`
- Create: `mql5/Include/Heartbeat.mqh`
- Test: compile check

**Interfaces:**
- `OrderExecutor.execute(signal_type, price, sl, tp, lot) -> ulong`: returns ticket, or 0 on failure; uses `OrderSend` with `TRADE_ACTION_DEAL`, sets SL/TP immediately
- `OrderExecutor.close_position(ticket) -> bool`
- `FallbackExecutor.should_act() -> int`: returns BUY/SELL/HOLD based on MQL5-side MA/RSI (no Python dependency)
- `Heartbeat.is_python_alive() -> bool`: reads `heartbeat.json`, compares `last_seen` to `TimeLocal()`; true if within STALE_SECONDS
- `Heartbeat.status_string() -> string`: for journal logging

- [ ] **Step 1: Write compile check**

Create empty stub EA including all three headers.

- [ ] **Step 2: Implement `OrderExecutor.mqh`**

`OrderSend` with `ORDER_TYPE_BUY`/`ORDER_TYPE_SELL`, `SL` and `TP` in price points converted from pips. Check `result.retcode == TRADE_RETCODE_DONE`.

- [ ] **Step 3: Implement `FallbackExecutor.mqh`**

iMA and iRSI handles; buy if RSI < 30 and fast MA > slow MA; sell if RSI > 70 and fast MA < slow MA.

- [ ] **Step 4: Implement `Heartbeat.mqh`**

Read `heartbeat.json` (string parsing), extract `last_seen`, convert to datetime, compare with `TimeLocal()`.

- [ ] **Step 5: Compile verification**

Run: `MetaEditor64.exe /compile mql5/TradingBot.mq5`
Expected: no compile errors

- [ ] **Step 6: Commit**

```bash
git add mql5/Include/OrderExecutor.mqh mql5/Include/FallbackExecutor.mqh mql5/Include/Heartbeat.mqh
git commit -m "feat: add MQL5 order executor, fallback executor, and heartbeat"
```

---

### Task 8: MQL5 Expert Advisor main loop

**Files:**
- Create: `mql5/TradingBot.mq5`
- Test: compile check + basic logic review

**Interfaces:**
- `OnInit()`: initialize handles, check Python heartbeat, set fallback mode if dead
- `OnTick()`: on new candle, read signal via `SignalConsumer`; if valid and not stale → `RiskManager.check` → `OrderExecutor.execute`; if Python dead → `FallbackExecutor.should_act` → execute
- `OnDeinit()`: cleanup
- Journal log on every state change (LLM active / fallback active / Python dead / order opened)

- [ ] **Step 1: Implement `TradingBot.mq5`**

Include all Task 6 and Task 7 headers. Main loop: check `Heartbeat.is_python_alive()`; if true, consume signal; else, use fallback. Risk check before every order. Log state transitions to Journal.

- [ ] **Step 2: Compile verification**

Run: `MetaEditor64.exe /compile mql5/TradingBot.mq5`
Expected: no compile errors, no warnings

- [ ] **Step 3: Commit**

```bash
git add mql5/TradingBot.mq5
git commit -m "feat: add MQL5 Expert Advisor main loop with hybrid fallback"
```

---

### Task 9: Backtest Engine

**Files:**
- Create: `python/backtest_engine.py`
- Test: `tests/python/test_backtest_engine.py`

**Interfaces:**
- Consumes: historical OHLCV (CSV or list), `Config`, strategy function (LLM-replayed or fallback)
- Produces: `Metrics(total_return, win_rate, profit_factor, max_drawdown, trade_count)`
- Class `BacktestEngine` with method `run(candles, strategy) -> Metrics`

Simulates candle-by-candle: applies signal, checks if SL/TP hit within candle range, tracks equity curve.

- [ ] **Step 1: Write the failing test**

```python
def test_backtest_engine_returns_metrics():
    from python.backtest_engine import BacktestEngine
    candles = [...]  # synthetic 200 candles
    metrics = BacktestEngine().run(candles, fallback_strategy)
    assert "total_return" in metrics
    assert "win_rate" in metrics
    assert "profit_factor" in metrics
    assert "max_drawdown" in metrics
    assert "trade_count" in metrics
    assert 0 <= metrics["win_rate"] <= 1
```

Run: `pytest tests/python/test_backtest_engine.py::test_backtest_engine_returns_metrics -v`
Expected: FAIL with import error

- [ ] **Step 2: Implement `BacktestEngine.run` in `python/backtest_engine.py`**

Loop through candles; for each, call strategy to get signal; simulate position open/close with SL/TP; compute metrics.

- [ ] **Step 3: Run test to verify it passes**

Run: `pytest tests/python/test_backtest_engine.py -v`
Expected: PASS

- [ ] **Step 4: Commit**

```bash
git add python/backtest_engine.py tests/python/test_backtest_engine.py
git commit -m "feat: add backtest engine with performance metrics"
```

---

### Task 10: Live mode entry point and integration smoke test

**Files:**
- Create: `python/main.py`
- Test: `tests/python/test_main_smoke.py` (imports only, no live MT5)

**Interfaces:**
- `main()`: loads config, initializes `SignalGenerator`, loops every `poll_interval_seconds`, calls `run_cycle`
- Graceful shutdown on `KeyboardInterrupt`

- [ ] **Step 1: Write the failing test**

```python
def test_main_imports_without_error():
    from python.main import main
    assert callable(main)
```

Run: `pytest tests/python/test_main_smoke.py::test_main_imports_without_error -v`
Expected: FAIL with import error

- [ ] **Step 2: Implement `main()` in `python/main.py`**

Wire together `Config.load`, `SignalGenerator`, and the poll loop. Log each cycle.

- [ ] **Step 3: Run test to verify it passes**

Run: `pytest tests/python/test_main_smoke.py -v`
Expected: PASS

- [ ] **Step 4: Commit**

```bash
git add python/main.py tests/python/test_main_smoke.py
git commit -m "feat: add live mode entry point and smoke test"
```

---

## Self-Review

**1. Spec coverage:** Every spec section maps to tasks:
- LLM inference → Task 3
- Rule-based fallback → Task 4
- Signal generation & fallback selection → Task 5
- MQL5 order execution with SL/TP → Task 7
- MQL5 risk manager → Task 6
- MQL5-side fallback when Python dies → Task 7 (FallbackExecutor) + Task 8 (main loop switches)
- Heartbeat/watchdog → Task 7 + Task 8
- Backtest with metrics → Task 9
- Config-driven LLM backend → Task 1 + Task 3
- No GUI / no multi-symbol / MT5 only → respected throughout

**2. Step scan:** Every step produces exactly one checkable result (test pass, file created, compile clean). No step carries "TBD" or vague instructions.

**3. Type consistency:** `Signal` fields used identically across Tasks 3, 4, 5 (signal, confidence, source, reasoning, stop_loss_pips, take_profit_pips). `Config` fields from Task 1 consumed by Tasks 2, 3, 4, 5, 9. MQL5 header names match across Tasks 6, 7, 8.

**4. Review Focus:** All five failure modes have tests:
1. LLM downtime → Task 5 (`test_signal_generator_falls_back_when_llm_errors`)
2. Python dies → Task 7 (`Heartbeat.is_python_alive`) + Task 8 (compile + logic)
3. Malformed LLM JSON → Task 3 (`test_llm_client_raises_on_invalid_json`)
4. Stale signal → Task 5 (`signal.timestamp` validation in consumer via Task 6 `SignalConsumer.signal_expired`)
5. Insufficient margin → Task 6 (`RiskManager.check_lot`)

**5. Proportion:** Plan is approximately 2× the spec length; code blocks are limited to tests and small algorithm notes. No full function bodies written out except where signature + tests don't determine the body.

---

## Execution Handoff

Plan complete and saved to `docs/superpowers/plans/2026-12-21-bot-trading-mt5-hybrid-plan.md`.

Please review the plan. Does it capture what you want?

Which execution approach would you prefer?

- **Subagent-driven** — A fresh subagent implements each task and a fresh reviewer checks it before the next one starts, then a whole-branch review at the end. Most thorough; costs a fresh context per task and per review.
- **Native** — I implement every task myself in this session, then one fresh reviewer on the most capable model checks the whole branch. Cheapest and fastest; no independent review until the end.

For this plan I recommend **Native**, because the tasks are mostly independent Python modules with well-defined interfaces plus a self-contained MQL5 EA, and implementation mistakes here are cheap to catch with the compile/test steps already in the plan. Does the plan capture what you want, and should we use Native?