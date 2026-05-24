"""
Notifier - Telegram notifications for trade events
"""

import logging
import aiohttp

logger = logging.getLogger("notifier")


class Notifier:
    def __init__(self, config: dict):
        self.enabled = config["telegram_enabled"]
        self.token = config.get("telegram_bot_token", "")
        self.chat_id = config.get("telegram_chat_id", "")

    async def send(self, message: str):
        if not self.enabled or not self.token or not self.chat_id:
            logger.info(f"[NOTIFY] {message}")
            return

        url = f"https://api.telegram.org/bot{self.token}/sendMessage"
        payload = {
            "chat_id": self.chat_id,
            "text": f"🤖 ScalpBot\n\n{message}",
            "parse_mode": "HTML",
        }
        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(url, json=payload, timeout=10) as resp:
                    if resp.status != 200:
                        logger.warning(f"Telegram send failed: {resp.status}")
        except Exception as e:
            logger.warning(f"Telegram error: {e}")
