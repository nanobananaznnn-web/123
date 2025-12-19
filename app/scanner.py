from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional

from app.config import Config
from app.mexc_client import MexcClient
from app.patterns import p1_blow_off, p2_volume_climax, p3_failed_breakout, p4_structure_break, p5_breakdown_retest
from app.scoring import score_patterns
from app.signal_sender import format_trigger_message, format_watch_message
from app.storage import Storage

logger = logging.getLogger(__name__)


@dataclass
class Candidate:
    symbol: str
    price: float
    vol24h: float
    change_1h: float
    change_4h: float
    change_24h: float


def _percent_change(start: float, end: float) -> float:
    if start == 0:
        return 0.0
    return ((end - start) / start) * 100


def _confidence(score: int) -> str:
    if score >= 8:
        return "high"
    if score >= 6:
        return "med"
    return "low"


class Scanner:
    def __init__(self, config: Config, storage: Storage, sender) -> None:
        self.config = config
        self.storage = storage
        self.sender = sender
        self.candidates: Dict[str, Candidate] = {}
        self.last_status: Dict[str, int] = {"contracts": 0, "candidates": 0}

    async def update_contracts(self, client: MexcClient) -> None:
        contracts = await client.fetch_contracts()
        now = datetime.now(timezone.utc)
        for contract in contracts:
            symbol = contract["symbol"]
            existing = await self.storage.get_contract(symbol)
            if not existing:
                await self.storage.upsert_contract(symbol, now, True)
            else:
                await self.storage.upsert_contract(symbol, existing["first_seen_at"], True)
        self.last_status["contracts"] = len(contracts)

    async def find_candidates(self, client: MexcClient) -> List[Candidate]:
        tickers = await client.fetch_tickers()
        contract_data = {c["symbol"]: c for c in await self.storage.get_contracts()}
        now = datetime.now(timezone.utc)
        candidates: List[Candidate] = []
        for ticker in tickers:
            symbol = ticker.get("symbol")
            if symbol not in contract_data:
                continue
            first_seen = contract_data[symbol]["first_seen_at"]
            if now - first_seen > timedelta(days=self.config.new_days):
                continue
            vol24h = float(ticker.get("volume", 0))
            if vol24h < self.config.min_vol24h_usdt:
                continue
            price = float(ticker.get("last", 0))
            candles_1h = await client.fetch_kline(symbol, "1h", limit=25)
            candles_4h = await client.fetch_kline(symbol, "4h", limit=8)
            change_1h = _percent_change(candles_1h[-2]["close"], candles_1h[-1]["close"]) if len(candles_1h) >= 2 else 0
            change_4h = _percent_change(candles_4h[-2]["close"], candles_4h[-1]["close"]) if len(candles_4h) >= 2 else 0
            change_24h = _percent_change(candles_1h[-25]["close"], candles_1h[-1]["close"]) if len(candles_1h) >= 25 else 0
            if not (
                change_1h >= self.config.overheat.get("pct_1h", 15)
                or change_4h >= self.config.overheat.get("pct_4h", 30)
                or change_24h >= self.config.overheat.get("pct_24h", 70)
            ):
                continue
            candidates.append(
                Candidate(
                    symbol=symbol,
                    price=price,
                    vol24h=vol24h,
                    change_1h=change_1h,
                    change_4h=change_4h,
                    change_24h=change_24h,
                )
            )
        self.last_status["candidates"] = len(candidates)
        return candidates

    async def evaluate_candidate(self, client: MexcClient, candidate: Candidate) -> None:
        cooldown = timedelta(minutes=self.config.cooldown_minutes)
        last_signal = await self.storage.last_signal_time(candidate.symbol)
        if last_signal and datetime.now(timezone.utc) - last_signal < cooldown:
            return
        candles_5m = await client.fetch_kline(candidate.symbol, "5m", limit=200)
        candles_15m = await client.fetch_kline(candidate.symbol, "15m", limit=200)
        candles_1m = await client.fetch_kline(candidate.symbol, "1m", limit=200)

        p1 = p1_blow_off(
            candles_5m,
            move_threshold=self.config.overheat.get("pct_1h", 20),
            wick_ratio=self.config.wick.get("upper_ratio", 0.6),
            wick_percent=self.config.wick.get("upper_percent", 0.8),
        )
        p2 = p2_volume_climax(candles_5m)
        p3 = p3_failed_breakout(candles_5m)
        p4 = p4_structure_break(candles_5m)
        window_min = int(self.config.breakdown.get("break_window_minutes_min", 30) / 5)
        window_max = int(self.config.breakdown.get("break_window_minutes_max", 90) / 5)
        p5 = p5_breakdown_retest(
            candles_5m,
            retest_delta=self.config.breakdown.get("retest_delta", 0.4),
            break_window_candles_min=window_min,
            break_window_candles_max=window_max,
        )
        patterns = {
            "P1": p1.triggered,
            "P2": p2.triggered,
            "P3": p3.triggered,
            "P4": p4.triggered,
            "P5": p5.triggered,
        }
        decision = score_patterns(patterns)
        watch_threshold = int(self.config.scoring.get("watch_threshold", 4))
        trigger_threshold = int(self.config.scoring.get("trigger_threshold", 7))
        link = f"https://futures.mexc.com/exchange/{candidate.symbol}"
        if decision.score >= trigger_threshold and patterns["P5"]:
            break_level = p5.meta.get("break_level")
            entry = break_level
            stop_high = max(c["high"] for c in candles_5m[-20:])
            buffer_pct = self.config.stop.get("buffer_pct", 0.5) / 100
            stop = stop_high * (1 + buffer_pct)
            t1 = min(c["low"] for c in candles_5m[-60:])
            t2 = min(c["low"] for c in candles_15m[-200:])
            peak = max(c["high"] for c in candles_15m[-200:])
            t3 = peak * 0.5
            late_threshold = self.config.signals.get("late_threshold_pct", 2)
            late = candidate.price <= entry * (1 - late_threshold / 100)
            if not late:
                message = format_trigger_message(
                    candidate.symbol,
                    entry,
                    stop,
                    [t1, t2, t3],
                    decision.patterns,
                    link,
                    funding=None,
                    cooldown_minutes=self.config.cooldown_minutes,
                    late=False,
                )
                await self.sender.send_message(message)
                await self.storage.add_signal(
                    candidate.symbol,
                    datetime.now(timezone.utc),
                    "SHORT_TRIGGER",
                    decision.score,
                    decision.patterns,
                    entry,
                    stop,
                    [t1, t2, t3],
                )
            else:
                message = format_trigger_message(
                    candidate.symbol,
                    entry,
                    stop,
                    [t1, t2, t3],
                    decision.patterns,
                    link,
                    funding=None,
                    cooldown_minutes=self.config.cooldown_minutes,
                    late=True,
                )
                await self.sender.send_message(message)
        elif decision.score >= watch_threshold:
            message = format_watch_message(
                candidate.symbol,
                candidate.price,
                candidate.change_1h,
                candidate.change_4h,
                candidate.change_24h,
                candidate.vol24h,
                decision.patterns,
                link,
                _confidence(decision.score),
            )
            await self.sender.send_message(message)
            await self.storage.add_signal(
                candidate.symbol,
                datetime.now(timezone.utc),
                "WATCH",
                decision.score,
                decision.patterns,
                None,
                None,
                None,
            )

    async def run(self) -> None:
        async with MexcClient() as client:
            while True:
                try:
                    await self.update_contracts(client)
                    candidates = await self.find_candidates(client)
                    for candidate in candidates:
                        await self.evaluate_candidate(client, candidate)
                except Exception as exc:  # noqa: BLE001
                    logger.exception("Scanner loop failed: %s", exc)
                await asyncio.sleep(15)

    async def metrics(self) -> Dict[str, int]:
        return self.last_status
