from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict

import yaml


@dataclass(frozen=True)
class Config:
    new_days: int
    min_vol24h_usdt: float
    max_spread_pct: float
    overheat: Dict[str, float]
    wick: Dict[str, float]
    breakdown: Dict[str, float]
    scoring: Dict[str, float]
    cooldown_minutes: int
    entry: Dict[str, float]
    stop: Dict[str, float]
    signals: Dict[str, float]
    telegram: Dict[str, str]


DEFAULT_CONFIG_PATH = Path("config.yml")


def load_config(path: str | Path | None = None) -> Config:
    config_path = Path(path or os.getenv("CONFIG_PATH") or DEFAULT_CONFIG_PATH)
    with config_path.open("r", encoding="utf-8") as handle:
        data = yaml.safe_load(handle) or {}
    data.setdefault("telegram", {})
    if os.getenv("TELEGRAM_TOKEN"):
        data["telegram"]["token"] = os.getenv("TELEGRAM_TOKEN")
    if os.getenv("TELEGRAM_CHAT_ID"):
        data["telegram"]["chat_id"] = os.getenv("TELEGRAM_CHAT_ID")
    return Config(
        new_days=int(data.get("new_days", 14)),
        min_vol24h_usdt=float(data.get("min_vol24h_usdt", 500000)),
        max_spread_pct=float(data.get("max_spread_pct", 0.3)),
        overheat=data.get("overheat", {}),
        wick=data.get("wick", {}),
        breakdown=data.get("breakdown", {}),
        scoring=data.get("scoring", {}),
        cooldown_minutes=int(data.get("cooldown_minutes", 45)),
        entry=data.get("entry", {}),
        stop=data.get("stop", {}),
        signals=data.get("signals", {}),
        telegram=data.get("telegram", {}),
    )


def config_to_dict(config: Config) -> Dict[str, Any]:
    return {
        "new_days": config.new_days,
        "min_vol24h_usdt": config.min_vol24h_usdt,
        "max_spread_pct": config.max_spread_pct,
        "overheat": config.overheat,
        "wick": config.wick,
        "breakdown": config.breakdown,
        "scoring": config.scoring,
        "cooldown_minutes": config.cooldown_minutes,
        "entry": config.entry,
        "stop": config.stop,
        "signals": config.signals,
        "telegram": {
            "token": "***" if config.telegram.get("token") else "",
            "chat_id": "***" if config.telegram.get("chat_id") else "",
        },
    }
