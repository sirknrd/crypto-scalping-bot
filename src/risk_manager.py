"""
Risk Manager - Protects capital with strict rules
Critical for small accounts ($10)
"""

import logging
from datetime import datetime

logger = logging.getLogger("risk_manager")


class RiskManager:
    def __init__(self, risk_config: dict, trading_config: dict):
        self.stop_loss_pct = risk_config["stop_loss_pct"]
        self.take_profit_pct = risk_config["take_profit_pct"]
        self.max_daily_loss_pct = risk_config["max_daily_loss_pct"]
        self.max_consecutive_losses = risk_config["max_consecutive_losses"]
        self.trailing_stop = risk_config["trailing_stop"]
        self.trailing_stop_pct = risk_config["trailing_stop_pct"]

        self.initial_capital = trading_config["initial_capital"]
        self.max_position_pct = trading_config["max_position_pct"]
        self.leverage = trading_config["leverage"]

        self.consecutive_losses = 0
        self.trade_history = []

    def calculate_position_size(self, balance: float, price: float) -> float:
        """
        Calculate safe position size for scalping with small capital.
        Returns quantity in base asset (e.g., BTC).
        """
        max_loss_per_trade = balance * self.stop_loss_pct
        position_value = (max_loss_per_trade / self.stop_loss_pct) * self.max_position_pct
        position_value_leveraged = position_value * self.leverage
        qty = position_value_leveraged / price

        # Round to Binance's minimum precision
        qty = round(qty, 3)

        logger.info(
            f"Position size: {qty} | Value: ${position_value:.2f} | "
            f"Max loss: ${max_loss_per_trade:.4f}"
        )
        return qty

    def calculate_sl_tp(self, entry_price: float, side: str) -> tuple[float, float]:
        """Calculate stop loss and take profit prices"""
        if side == "BUY":
            sl = entry_price * (1 - self.stop_loss_pct)
            tp = entry_price * (1 + self.take_profit_pct)
        else:  # SELL
            sl = entry_price * (1 + self.stop_loss_pct)
            tp = entry_price * (1 - self.take_profit_pct)
        return round(sl, 2), round(tp, 2)

    def update_trailing_stop(self, entry_price: float, current_price: float,
                              current_sl: float, side: str) -> float:
        """Update trailing stop loss"""
        if not self.trailing_stop:
            return current_sl

        if side == "BUY":
            profit_pct = (current_price - entry_price) / entry_price
            if profit_pct > self.trailing_stop_pct:
                new_sl = current_price * (1 - self.trailing_stop_pct)
                return max(current_sl, round(new_sl, 2))
        else:
            profit_pct = (entry_price - current_price) / entry_price
            if profit_pct > self.trailing_stop_pct:
                new_sl = current_price * (1 + self.trailing_stop_pct)
                return min(current_sl, round(new_sl, 2))

        return current_sl

    def can_trade(self, daily_pnl: float) -> bool:
        """Check if risk limits allow new trades"""
        max_daily_loss = self.initial_capital * self.max_daily_loss_pct

        if daily_pnl < -max_daily_loss:
            logger.warning(f"🛑 Daily loss limit reached: ${daily_pnl:.4f}")
            return False

        if self.consecutive_losses >= self.max_consecutive_losses:
            logger.warning(f"🛑 {self.consecutive_losses} consecutive losses. Pausing...")
            return False

        return True

    def record_trade(self, pnl: float):
        """Record trade result for risk tracking"""
        self.trade_history.append({
            "time": datetime.now().isoformat(),
            "pnl": pnl
        })

        if pnl < 0:
            self.consecutive_losses += 1
        else:
            self.consecutive_losses = 0

    @property
    def win_rate(self) -> float:
        if not self.trade_history:
            return 0.0
        wins = sum(1 for t in self.trade_history if t["pnl"] > 0)
        return wins / len(self.trade_history) * 100
