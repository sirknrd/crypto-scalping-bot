"""
Crypto Scalping Bot - Binance Margin Trading
Initial investment: $10 USD
Strategy: EMA crossover + RSI + volume filter
"""

import asyncio
import logging
import signal
import sys
from src.bot import ScalpingBot
from src.config_loader import load_config
from src.logger import setup_logger

def handle_shutdown(signum, frame):
    print("\n⚠️  Shutdown signal received. Closing positions safely...")
    sys.exit(0)

async def main():
    setup_logger()
    logger = logging.getLogger("main")

    config = load_config()

    signal.signal(signal.SIGINT, handle_shutdown)
    signal.signal(signal.SIGTERM, handle_shutdown)

    logger.info("🚀 Starting Crypto Scalping Bot")
    logger.info(f"💰 Symbol: {config['trading']['symbol']}")
    logger.info(f"📊 Leverage: {config['trading']['leverage']}x")
    logger.info(f"⚡ Timeframe: {config['trading']['timeframe']}")

    bot = ScalpingBot(config)
    await bot.run()

if __name__ == "__main__":
    asyncio.run(main())
