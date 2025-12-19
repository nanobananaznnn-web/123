from __future__ import annotations

import logging
from typing import List, Optional

import httpx

logger = logging.getLogger(__name__)


class TelegramSender:
    def __init__(self, token: str, chat_id: str) -> None:
        self.token = token
        self.chat_id = chat_id

    async def send_message(self, text: str) -> None:
        if not self.token or not self.chat_id:
            logger.info("Telegram credentials not set; skipping message")
            return
        url = f"https://api.telegram.org/bot{self.token}/sendMessage"
        payload = {"chat_id": self.chat_id, "text": text, "parse_mode": "HTML"}
        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.post(url, json=payload)
            response.raise_for_status()


def format_watch_message(
    symbol: str,
    price: float,
    change_1h: float,
    change_4h: float,
    change_24h: float,
    vol24h: float,
    patterns: List[str],
    link: str,
    confidence: str,
) -> str:
    return (
        f"🟡 WATCH (Overheat) — {symbol}\n"
        f"Price: {price:.6f}\n"
        f"1h/4h/24h: {change_1h:.1f}% / {change_4h:.1f}% / {change_24h:.1f}%\n"
        f"Vol24h: {vol24h:,.0f} USDT\n"
        f"Patterns: {', '.join(patterns)}\n"
        f"Action: wait breakdown+retest\n"
        f"Confidence: {confidence}\n"
        f"{link}"
    )


def format_trigger_message(
    symbol: str,
    entry: float,
    stop: float,
    targets: List[float],
    patterns: List[str],
    link: str,
    funding: Optional[float],
    cooldown_minutes: int,
    late: bool,
) -> str:
    funding_text = f"Funding: {funding:.3f}%\n" if funding is not None else ""
    late_text = "⚠️ LATE ENTRY\n" if late else ""
    targets_text = ", ".join(f"{target:.6f}" for target in targets)
    return (
        f"🔴 SHORT TRIGGER — {symbol}\n"
        f"{late_text}"
        f"Entry: {entry:.6f}\n"
        f"Stop: {stop:.6f}\n"
        f"Targets: {targets_text}\n"
        f"Patterns: {', '.join(patterns)}\n"
        f"{funding_text}"
        f"Cooldown: {cooldown_minutes} min\n"
        f"{link}"
    )
