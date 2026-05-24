"""
ScalpingBot - Core trading engine
Strategy: EMA crossover confirmed by RSI + volume filter
"""

import asyncio
import logging
import time
from datetime import datetime, timedelta
from typing import Optional

from binance import AsyncClient, BinanceSocketManager
from binance.exceptions import BinanceAPIException

from src.strategy import ScalpingStrategy
from src.risk_manager import RiskManager
from src.order_manager import OrderManager
from src.notifier import Notifier

logger = logging.getLogger("bot")


class ScalpingBot:
    def __init__(self, config: dict):
        self.config = config
        self.client: Optional[AsyncClient] = None
        self.symbol = config["trading"]["symbol"]
        self.leverage = config["trading"]["leverage"]
        self.timeframe = config["trading"]["timeframe"]
        self.testnet = config["binance"]["testnet"]

        self.strategy = ScalpingStrategy(config["strategy"])
        self.risk_manager = RiskManager(config["risk"], config["trading"])
        self.notifier = Notifier(config["notifications"])

        self.running = False
        self.daily_pnl = 0.0
        self.session_start = datetime.now()
        self.trade_count = 0

    async def _init_client(self):
        logger.info(f"{'🧪 TESTNET' if self.testnet else '🔴 LIVE'} mode")
        self.client = await AsyncClient.create(
            api_key=self.config["binance"]["api_key"],
            api_secret=self.config["binance"]["api_secret"],
            testnet=self.testnet,
        )
        self.order_manager = OrderManager(
            self.client, self.symbol, self.leverage,
            self.config["trading"], self.config["risk"]
        )

    async def _setup_margin(self):
        """Configure isolated margin and leverage"""
        try:
            await self.client.futures_change_margin_type(
                symbol=self.symbol,
                marginType=self.config["trading"]["margin_type"]
            )
        except BinanceAPIException as e:
            if "No need to change margin type" not in str(e):
                raise e

        await self.client.futures_change_leverage(
            symbol=self.symbol,
            leverage=self.leverage
        )
        logger.info(f"✅ Margin configured: {self.config['trading']['margin_type']} | {self.leverage}x leverage")

    async def run(self):
        """Main bot loop"""
        await self._init_client()
        await self._setup_margin()

        balance = await self.order_manager.get_balance()
        logger.info(f"💼 Available balance: ${balance:.2f} USDT")

        if balance < 5:
            raise ValueError(f"❌ Insufficient balance: ${balance:.2f}. Minimum $5 required.")

        self.running = True
        await self.notifier.send(
            f"🤖 Scalping Bot Started\n"
            f"Symbol: {self.symbol}\n"
            f"Balance: ${balance:.2f}\n"
            f"Leverage: {self.leverage}x\n"
            f"Mode: {'TESTNET' if self.testnet else '🔴 LIVE'}"
        )

        logger.info("📡 Starting market data stream...")
        await asyncio.gather(
            self._trading_loop(),
            self._daily_summary_loop()
        )

    async def _trading_loop(self):
        """Main trading loop - processes candles and executes trades"""
        consecutive_errors = 0

        while self.running:
            try:
                # Fetch recent candles
                candles = await self.client.futures_klines(
                    symbol=self.symbol,
                    interval=self.timeframe,
                    limit=self.config["strategy"]["min_candles"] + 10
                )

                signal = self.strategy.analyze(candles)

                if not self.risk_manager.can_trade(self.daily_pnl):
                    logger.warning("🛑 Risk limits reached. Waiting for next session...")
                    await asyncio.sleep(300)
                    continue

                open_position = await self.order_manager.get_open_position()

                if open_position:
                    # Manage existing position
                    closed, pnl = await self.order_manager.manage_position(
                        open_position, signal
                    )
                    if closed:
                        self.daily_pnl += pnl
                        self.trade_count += 1
                        emoji = "✅" if pnl > 0 else "❌"
                        msg = f"{emoji} Trade closed | PnL: ${pnl:.4f} | Daily: ${self.daily_pnl:.4f}"
                        logger.info(msg)
                        await self.notifier.send(msg)
                        self.risk_manager.record_trade(pnl)

                elif signal in ("BUY", "SELL"):
                    # Open new position
                    balance = await self.order_manager.get_balance()
                    qty = self.risk_manager.calculate_position_size(
                        balance, await self._get_price()
                    )
                    if qty > 0:
                        order = await self.order_manager.open_position(signal, qty)
                        if order:
                            logger.info(f"📈 {signal} position opened | Qty: {qty}")
                            await self.notifier.send(
                                f"📈 {signal} opened\nQty: {qty}\nPrice: {order.get('avgPrice', 'N/A')}"
                            )

                consecutive_errors = 0
                await asyncio.sleep(self._get_candle_wait())

            except BinanceAPIException as e:
                consecutive_errors += 1
                logger.error(f"Binance API error: {e}")
                if consecutive_errors >= 5:
                    await self.notifier.send(f"🚨 Bot error: {e}")
                    consecutive_errors = 0
                await asyncio.sleep(30)

            except Exception as e:
                logger.exception(f"Unexpected error: {e}")
                await asyncio.sleep(10)

    async def _get_price(self) -> float:
        ticker = await self.client.futures_symbol_ticker(symbol=self.symbol)
        return float(ticker["price"])

    def _get_candle_wait(self) -> int:
        """Wait until next candle close"""
        timeframe_seconds = {"1m": 60, "3m": 180, "5m": 300}
        return timeframe_seconds.get(self.timeframe, 60) - (int(time.time()) % 60)

    async def _daily_summary_loop(self):
        """Send daily PnL summary"""
        while self.running:
            await asyncio.sleep(86400)  # 24 hours
            summary = (
                f"📊 Daily Summary\n"
                f"Date: {datetime.now().strftime('%Y-%m-%d')}\n"
                f"Trades: {self.trade_count}\n"
                f"PnL: ${self.daily_pnl:.4f}\n"
            )
            logger.info(summary)
            await self.notifier.send(summary)
            self.daily_pnl = 0.0
            self.trade_count = 0
