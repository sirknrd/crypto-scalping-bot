# 🤖 Crypto Scalping Bot — Binance Futures

A Python scalping bot for Binance Futures using **EMA crossover + RSI + Volume filter** strategy. Designed for small accounts starting with **$10 USD** and 3x leverage.

> ⚠️ **DISCLAIMER**: Trading crypto with leverage carries extreme risk. You can lose your entire investment. Always test on **testnet** first. This is educational software — trade at your own risk.

---

## 📐 Strategy

| Indicator | Purpose |
|-----------|---------|
| EMA 8 / EMA 21 | Trend direction crossover |
| RSI 14 | Momentum filter (avoid overbought/oversold entries) |
| Volume × 1.5 | Confirm signal with above-average volume |

**Entry signals:**
- **BUY**: EMA8 crosses above EMA21 + RSI < 70 + volume spike
- **SELL (Short)**: EMA8 crosses below EMA21 + RSI > 30 + volume spike

**Risk management:**
- Stop Loss: 0.4% from entry
- Take Profit: 0.8% from entry (2:1 risk/reward)
- Trailing stop: activates after 0.3% profit
- Max daily loss: 10% of account
- Pauses after 4 consecutive losses

---

## 🚀 Quick Start

### 1. Clone & install

```bash
git clone https://github.com/YOUR_USERNAME/crypto-scalping-bot.git
cd crypto-scalping-bot
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Configure API keys

```bash
cp .env.example .env
# Edit .env with your Binance API keys
```

Get your keys at: https://www.binance.com/en/my/settings/api-management

> ⚠️ For Futures trading, enable **Futures** permission on your API key. Do NOT enable withdrawals.

### 3. Run on Testnet first (REQUIRED)

```bash
# .env should have BINANCE_TESTNET=true
python main.py
```

Testnet URL: https://testnet.binancefuture.com

### 4. Backtest the strategy

```bash
python backtest.py --symbol BTCUSDT --days 7
```

### 5. Go live (when you're confident)

```bash
# Change in .env:
BINANCE_TESTNET=false
python main.py
```

---

## 💰 Capital Math ($10 example)

| Setting | Value |
|---------|-------|
| Capital | $10 USDT |
| Leverage | 3x |
| Exposure | $30 |
| Stop Loss | 0.4% → -$0.04/trade |
| Take Profit | 0.8% → +$0.08/trade |
| Daily loss limit | $1.00 (10%) |

> With 3x leverage, fees matter a lot. Binance Futures maker: 0.02%, taker: 0.04%. Each round trip costs ~$0.024 on a $30 position.

---

## ⚙️ Configuration

Edit `config/settings.yaml`:

```yaml
trading:
  symbol: "BTCUSDT"     # or ETHUSDT, SOLUSDT, etc.
  leverage: 3           # Recommended: 2-5x for small accounts
  timeframe: "1m"       # 1m, 3m, 5m

risk:
  stop_loss_pct: 0.004  # 0.4%
  take_profit_pct: 0.008 # 0.8%
  max_daily_loss_pct: 0.10
```

---

## 📁 Project Structure

```
crypto-scalping-bot/
├── main.py              # Entry point
├── backtest.py          # Backtesting tool
├── config/
│   └── settings.yaml   # Configuration
├── src/
│   ├── bot.py           # Main bot loop
│   ├── strategy.py      # EMA + RSI + Volume strategy
│   ├── risk_manager.py  # Position sizing & risk rules
│   ├── order_manager.py # Binance order execution
│   ├── notifier.py      # Telegram notifications
│   └── config_loader.py # Config + env var loader
├── logs/                # Trade logs
└── tests/               # Unit tests
```

---

## 📱 Telegram Notifications (Optional)

1. Create a bot via [@BotFather](https://t.me/BotFather)
2. Get your chat ID via [@userinfobot](https://t.me/userinfobot)
3. Set in `.env`:
```
TELEGRAM_TOKEN=your_token
TELEGRAM_CHAT_ID=your_chat_id
```
4. Enable in `config/settings.yaml`:
```yaml
notifications:
  telegram_enabled: true
```

---

## ⚠️ Important Warnings

- **Start on testnet**. Do not skip this step.
- Binance minimum order is ~$5. With $10, you have very little margin for error.
- High leverage amplifies losses. 3x leverage means a 33% move wipes your position.
- Scalping on 1m charts generates many trades → fees add up quickly.
- Past backtest performance does NOT guarantee future results.
- Never invest money you can't afford to lose.

---

## 📄 License

MIT License — use freely, trade responsibly.
