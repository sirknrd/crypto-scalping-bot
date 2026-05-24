"""
Configuration loader - merges YAML config with environment variables
"""

import os
import yaml
import logging
from pathlib import Path

logger = logging.getLogger("config_loader")

CONFIG_PATH = Path(__file__).parent.parent / "config" / "settings.yaml"


def load_config() -> dict:
    with open(CONFIG_PATH, "r") as f:
        config = yaml.safe_load(f)

    # Override with environment variables (for security)
    if os.getenv("BINANCE_API_KEY"):
        config["binance"]["api_key"] = os.getenv("BINANCE_API_KEY")
    if os.getenv("BINANCE_API_SECRET"):
        config["binance"]["api_secret"] = os.getenv("BINANCE_API_SECRET")
    if os.getenv("TELEGRAM_TOKEN"):
        config["notifications"]["telegram_bot_token"] = os.getenv("TELEGRAM_TOKEN")
    if os.getenv("TELEGRAM_CHAT_ID"):
        config["notifications"]["telegram_chat_id"] = os.getenv("TELEGRAM_CHAT_ID")
    if os.getenv("BINANCE_TESTNET", "").lower() == "false":
        config["binance"]["testnet"] = False

    _validate_config(config)
    return config


def _validate_config(config: dict):
    if not config["binance"]["api_key"] or not config["binance"]["api_secret"]:
        raise ValueError(
            "❌ Binance API keys not set. "
            "Set BINANCE_API_KEY and BINANCE_API_SECRET environment variables."
        )

    leverage = config["trading"]["leverage"]
    if leverage > 10:
        logger.warning(f"⚠️  High leverage ({leverage}x) is very risky with small capital!")

    if config["trading"]["initial_capital"] < 5:
        raise ValueError("❌ Minimum initial capital is $5 (Binance minimum order size)")

    logger.info("✅ Configuration loaded and validated")
