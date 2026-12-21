from __future__ import annotations

from typing import Callable

from .config import Config
from .signal import Signal

Strategy = Callable[[list], Signal]


class BacktestEngine:
    """Candle-by-candle backtest for strategy comparison.

    Simplifications (v1):
    - One position at a time (mirrors EA max_positions=1).
    - P&L approximated as price-difference * lot (no swap/commission/margin math).
    - If both SL and TP are inside one candle, SL is assumed hit first (conservative).
    - Positions still open at the end are closed at the final close.
    """

    def __init__(self, config: Config | None = None, initial_balance: float = 10000.0):
        self.config = config or Config()
        self.initial_balance = initial_balance

    def run(self, candles: list[dict], strategy: Strategy) -> dict:
        balance = self.initial_balance
        equity_curve: list[float] = [balance]
        position: dict | None = None
        trades: list[float] = []

        pip = self.config.pip_size
        lot = self.config.risk_lot_size

        def close_position(exit_price: float, index: int) -> None:
            nonlocal balance, position
            if position is None:
                return
            side = position["side"]
            entry = position["entry"]
            pnl = (exit_price - entry) * lot if side == "buy" else (entry - exit_price) * lot
            balance += pnl
            trades.append(pnl)
            position = None

        for i, candle in enumerate(candles):
            # 1) check SL/TP against this candle's range
            if position is not None:
                if position["side"] == "buy":
                    if candle["low"] <= position["sl"]:
                        close_position(position["sl"], i)
                    elif candle["high"] >= position["tp"]:
                        close_position(position["tp"], i)
                else:
                    if candle["high"] >= position["sl"]:
                        close_position(position["sl"], i)
                    elif candle["low"] <= position["tp"]:
                        close_position(position["tp"], i)

            # 2) ask strategy for a signal on history up to this candle
            signal = strategy(candles[: i + 1])
            if signal.signal in ("buy", "sell"):
                if position is not None and position["side"] != signal.signal:
                    close_position(candle["close"], i)  # reversal
                if position is None:
                    entry = candle["close"]
                    if signal.signal == "buy":
                        sl = entry - signal.stop_loss_pips * pip
                        tp = entry + signal.take_profit_pips * pip
                    else:
                        sl = entry + signal.stop_loss_pips * pip
                        tp = entry - signal.take_profit_pips * pip
                    position = {"side": signal.signal, "entry": entry, "sl": sl, "tp": tp}

            # 3) mark-to-market equity
            equity = balance
            if position is not None:
                close_ref = candle["close"]
                equity += (
                    (close_ref - position["entry"]) * lot
                    if position["side"] == "buy"
                    else (position["entry"] - close_ref) * lot
                )
            equity_curve.append(equity)

        # close any remaining position at final close
        if position is not None and candles:
            close_position(candles[-1]["close"], len(candles) - 1)
            equity_curve[-1] = balance

        return self._metrics(balance, equity_curve, trades)

    def _metrics(self, final_balance: float, equity_curve: list[float], trades: list[float]) -> dict:
        wins = [t for t in trades if t > 0]
        losses = [t for t in trades if t < 0]
        gross_profit = sum(wins)
        gross_loss = abs(sum(losses))

        if not trades:
            profit_factor = 0.0
        elif gross_loss == 0:
            profit_factor = float("inf")
        else:
            profit_factor = gross_profit / gross_loss

        peak = equity_curve[0]
        max_drawdown = 0.0
        for e in equity_curve:
            peak = max(peak, e)
            if peak > 0:
                max_drawdown = max(max_drawdown, (peak - e) / peak)

        return {
            "total_return": (final_balance - self.initial_balance) / self.initial_balance,
            "win_rate": len(wins) / len(trades) if trades else 0.0,
            "profit_factor": profit_factor,
            "max_drawdown": max_drawdown,
            "trade_count": len(trades),
            "trades": trades,
        }