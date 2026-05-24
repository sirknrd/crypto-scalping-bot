"""
Scalping Strategy - EMA Crossover + RSI + Volume Filter

Signal Logic:
  BUY  when: EMA fast crosses above EMA slow + RSI < 65 + Volume spike
  SELL when: EMA fast crosses below EMA slow + RSI > 35 + Volume spike
  HOLD otherwise
"""

import logging
import numpy as np
from typing import Literal

logger = logging.getLogger("strategy")

Signal = Literal["BUY", "SELL", "HOLD"]


def ema(values: np.ndarray, period: int) -> np.ndarray:
    result = np.full_like(values, np.nan)
    k = 2.0 / (period + 1)
    result[period - 1] = values[:period].mean()
    for i in range(period, len(values)):
        result[i] = values[i] * k + result[i - 1] * (1 - k)
    return result


def rsi(values: np.ndarray, period: int = 14) -> np.ndarray:
    delta = np.diff(values)
    gains = np.where(delta > 0, delta, 0.0)
    losses = np.where(delta < 0, -delta, 0.0)

    avg_gain = np.full(len(values), np.nan)
    avg_loss = np.full(len(values), np.nan)
    avg_gain[period] = gains[:period].mean()
    avg_loss[period] = losses[:period].mean()

    for i in range(period + 1, len(values)):
        avg_gain[i] = (avg_gain[i - 1] * (period - 1) + gains[i - 1]) / period
        avg_loss[i] = (avg_loss[i - 1] * (period - 1) + losses[i - 1]) / period

    rs = np.where(avg_loss == 0, 100.0, avg_gain / avg_loss)
    rsi_values = 100 - (100 / (1 + rs))
    rsi_values[:period] = np.nan
    return rsi_values


class ScalpingStrategy:
    def __init__(self, config: dict):
        self.ema_fast = config["ema_fast"]
        self.ema_slow = config["ema_slow"]
        self.rsi_period = config["rsi_period"]
        self.rsi_overbought = config["rsi_overbought"]
        self.rsi_oversold = config["rsi_oversold"]
        self.volume_multiplier = config["volume_multiplier"]
        self.prev_cross = None  # track last crossover direction

    def analyze(self, candles: list) -> Signal:
        """
        candles: list of Binance kline data
        Returns BUY, SELL, or HOLD
        """
        if len(candles) < self.ema_slow + 5:
            return "HOLD"

        closes = np.array([float(c[4]) for c in candles])
        volumes = np.array([float(c[5]) for c in candles])

        ema_f = ema(closes, self.ema_fast)
        ema_s = ema(closes, self.ema_slow)
        rsi_v = rsi(closes, self.rsi_period)

        i = -1  # current (last closed) candle
        p = -2  # previous candle

        # Check for valid values
        if any(np.isnan([ema_f[i], ema_f[p], ema_s[i], ema_s[p], rsi_v[i]])):
            return "HOLD"

        # Volume filter: current volume > avg(last 20) * multiplier
        avg_volume = volumes[-21:-1].mean()
        volume_ok = volumes[i] > avg_volume * self.volume_multiplier

        # EMA crossover detection
        cross_up = ema_f[p] <= ema_s[p] and ema_f[i] > ema_s[i]
        cross_down = ema_f[p] >= ema_s[p] and ema_f[i] < ema_s[i]

        rsi_now = rsi_v[i]

        # Generate signal
        if cross_up and rsi_now < self.rsi_overbought and volume_ok:
            if self.prev_cross != "BUY":
                self.prev_cross = "BUY"
                logger.info(f"📈 BUY signal | RSI: {rsi_now:.1f} | Vol: {volumes[i]:.0f}")
                return "BUY"

        elif cross_down and rsi_now > self.rsi_oversold and volume_ok:
            if self.prev_cross != "SELL":
                self.prev_cross = "SELL"
                logger.info(f"📉 SELL signal | RSI: {rsi_now:.1f} | Vol: {volumes[i]:.0f}")
                return "SELL"

        return "HOLD"
