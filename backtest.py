"""
Backtester - Test strategy on historical data before going live
Usage: python backtest.py --symbol BTCUSDT --days 30
"""

import argparse
import asyncio
import logging
from binance import AsyncClient
from src.strategy import ScalpingStrategy
from src.risk_manager import RiskManager
from src.config_loader import load_config

logging.basicConfig(level=logging.INFO, format="%(message)s")
logger = logging.getLogger("backtest")


async def run_backtest(symbol: str, days: int, config: dict):
    client = await AsyncClient.create(
        api_key=config["binance"]["api_key"],
        api_secret=config["binance"]["api_secret"],
        testnet=True,
    )

    strategy = ScalpingStrategy(config["strategy"])
    risk = RiskManager(config["risk"], config["trading"])

    logger.info(f"\n{'='*50}")
    logger.info(f"BACKTEST: {symbol} | Last {days} days | Timeframe: 1m")
    logger.info(f"{'='*50}")

    # Fetch historical candles
    candles = await client.get_historical_klines(
        symbol=symbol,
        interval="1m",
        limit=min(days * 1440, 1000)  # Binance limit: 1000 candles per request
    )
    await client.close_connection()

    # Simulate trading
    capital = config["trading"]["initial_capital"]
    initial_capital = capital
    leverage = config["trading"]["leverage"]
    trades = []
    position = None

    for i in range(60, len(candles)):
        window = candles[:i+1]
        signal = strategy.analyze(window)
        price = float(candles[i][4])

        if position is None and signal in ("BUY", "SELL"):
            qty = risk.calculate_position_size(capital, price)
            if qty > 0:
                sl, tp = risk.calculate_sl_tp(price, signal)
                position = {"side": signal, "entry": price, "qty": qty, "sl": sl, "tp": tp}

        elif position:
            side = position["side"]
            sl, tp = position["sl"], position["tp"]

            hit_tp = (side == "BUY" and price >= tp) or (side == "SELL" and price <= tp)
            hit_sl = (side == "BUY" and price <= sl) or (side == "SELL" and price >= sl)

            if hit_tp or hit_sl:
                exit_price = tp if hit_tp else sl
                pnl_pct = ((exit_price - position["entry"]) / position["entry"])
                if side == "SELL":
                    pnl_pct = -pnl_pct
                pnl = position["qty"] * position["entry"] * pnl_pct * leverage
                # Subtract fees (Binance futures taker: 0.04%)
                fees = position["qty"] * position["entry"] * 0.0004 * 2
                pnl -= fees
                capital += pnl
                trades.append({"pnl": pnl, "type": "TP" if hit_tp else "SL"})
                position = None

    # Results
    wins = [t for t in trades if t["pnl"] > 0]
    losses = [t for t in trades if t["pnl"] <= 0]
    total_pnl = sum(t["pnl"] for t in trades)

    logger.info(f"\n📊 BACKTEST RESULTS")
    logger.info(f"{'─'*40}")
    logger.info(f"Total trades:    {len(trades)}")
    logger.info(f"Winners:         {len(wins)} ({len(wins)/max(len(trades),1)*100:.1f}%)")
    logger.info(f"Losers:          {len(losses)}")
    logger.info(f"Total PnL:       ${total_pnl:.4f}")
    logger.info(f"Final capital:   ${capital:.4f}")
    logger.info(f"Return:          {(capital/initial_capital-1)*100:.2f}%")
    logger.info(f"{'─'*40}\n")

    return capital


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Backtest scalping strategy")
    parser.add_argument("--symbol", default="BTCUSDT")
    parser.add_argument("--days", type=int, default=7)
    args = parser.parse_args()

    config = load_config()
    asyncio.run(run_backtest(args.symbol, args.days, config))
