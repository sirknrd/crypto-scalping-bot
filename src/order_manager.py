"""
Order Manager - Handles all Binance Futures order execution
"""

import logging
from typing import Optional

from binance import AsyncClient
from binance.exceptions import BinanceAPIException

from src.risk_manager import RiskManager

logger = logging.getLogger("order_manager")


class OrderManager:
    def __init__(self, client: AsyncClient, symbol: str, leverage: int,
                 trading_config: dict, risk_config: dict):
        self.client = client
        self.symbol = symbol
        self.leverage = leverage
        self.risk_manager = RiskManager(risk_config, trading_config)
        self._open_position = None
        self._entry_price = None
        self._current_sl = None

    async def get_balance(self) -> float:
        """Get USDT futures balance"""
        account = await self.client.futures_account_balance()
        for asset in account:
            if asset["asset"] == "USDT":
                return float(asset["withdrawAvailable"])
        return 0.0

    async def get_open_position(self) -> Optional[dict]:
        """Get current open position for symbol"""
        positions = await self.client.futures_position_information(symbol=self.symbol)
        for pos in positions:
            amt = float(pos["positionAmt"])
            if abs(amt) > 0:
                return {
                    "side": "BUY" if amt > 0 else "SELL",
                    "qty": abs(amt),
                    "entry_price": float(pos["entryPrice"]),
                    "unrealized_pnl": float(pos["unRealizedProfit"]),
                    "mark_price": float(pos["markPrice"]),
                }
        return None

    async def open_position(self, side: str, qty: float) -> Optional[dict]:
        """Open a new position with automatic SL/TP"""
        try:
            # Market entry
            order = await self.client.futures_create_order(
                symbol=self.symbol,
                side=side,
                type="MARKET",
                quantity=qty,
            )

            entry_price = float(order.get("avgPrice", 0))
            if entry_price == 0:
                ticker = await self.client.futures_symbol_ticker(symbol=self.symbol)
                entry_price = float(ticker["price"])

            sl, tp = self.risk_manager.calculate_sl_tp(entry_price, side)
            self._entry_price = entry_price
            self._current_sl = sl

            close_side = "SELL" if side == "BUY" else "BUY"

            # Place Stop Loss
            await self.client.futures_create_order(
                symbol=self.symbol,
                side=close_side,
                type="STOP_MARKET",
                stopPrice=sl,
                closePosition=True,
                timeInForce="GTE_GTC",
            )

            # Place Take Profit
            await self.client.futures_create_order(
                symbol=self.symbol,
                side=close_side,
                type="TAKE_PROFIT_MARKET",
                stopPrice=tp,
                closePosition=True,
                timeInForce="GTE_GTC",
            )

            logger.info(f"✅ {side} opened | Entry: {entry_price} | SL: {sl} | TP: {tp}")
            return order

        except BinanceAPIException as e:
            logger.error(f"Failed to open position: {e}")
            return None

    async def manage_position(self, position: dict, signal: str) -> tuple[bool, float]:
        """
        Manage open position: update trailing stop, check for exit signal.
        Returns (closed: bool, pnl: float)
        """
        mark_price = position["mark_price"]
        entry_price = position["entry_price"]
        side = position["side"]
        pnl = position["unrealized_pnl"]

        # Update trailing stop
        if self._current_sl is not None:
            new_sl = self.risk_manager.update_trailing_stop(
                entry_price, mark_price, self._current_sl, side
            )
            if new_sl != self._current_sl:
                await self._update_stop_loss(new_sl, side)
                self._current_sl = new_sl

        # Exit on opposite signal
        exit_condition = (side == "BUY" and signal == "SELL") or \
                         (side == "SELL" and signal == "BUY")

        if exit_condition:
            closed = await self._close_position(position["qty"], side)
            return closed, pnl if closed else (False, 0.0)

        return False, 0.0

    async def _update_stop_loss(self, new_sl: float, side: str):
        """Cancel and replace stop loss order"""
        try:
            await self.client.futures_cancel_all_open_orders(symbol=self.symbol)
            close_side = "SELL" if side == "BUY" else "BUY"
            await self.client.futures_create_order(
                symbol=self.symbol,
                side=close_side,
                type="STOP_MARKET",
                stopPrice=new_sl,
                closePosition=True,
                timeInForce="GTE_GTC",
            )
            logger.info(f"🔄 Trailing SL updated to {new_sl}")
        except BinanceAPIException as e:
            logger.error(f"Failed to update SL: {e}")

    async def _close_position(self, qty: float, side: str) -> bool:
        """Market close a position"""
        try:
            close_side = "SELL" if side == "BUY" else "BUY"
            await self.client.futures_create_order(
                symbol=self.symbol,
                side=close_side,
                type="MARKET",
                quantity=qty,
                reduceOnly=True,
            )
            await self.client.futures_cancel_all_open_orders(symbol=self.symbol)
            logger.info(f"✅ Position closed (signal exit)")
            return True
        except BinanceAPIException as e:
            logger.error(f"Failed to close position: {e}")
            return False
