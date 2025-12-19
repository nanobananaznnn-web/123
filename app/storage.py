from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

import aiosqlite


class Storage:
    def __init__(self, db_path: str = "data.db") -> None:
        self.db_path = Path(db_path)

    async def init(self) -> None:
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                """
                CREATE TABLE IF NOT EXISTS contracts (
                    symbol TEXT PRIMARY KEY,
                    first_seen_at TEXT NOT NULL,
                    is_active INTEGER NOT NULL
                )
                """
            )
            await db.execute(
                """
                CREATE TABLE IF NOT EXISTS signals (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    symbol TEXT NOT NULL,
                    ts TEXT NOT NULL,
                    type TEXT NOT NULL,
                    score INTEGER NOT NULL,
                    patterns_json TEXT NOT NULL,
                    entry REAL,
                    stop REAL,
                    targets_json TEXT
                )
                """
            )
            await db.commit()

    async def upsert_contract(self, symbol: str, first_seen_at: datetime, is_active: bool) -> None:
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                """
                INSERT INTO contracts (symbol, first_seen_at, is_active)
                VALUES (?, ?, ?)
                ON CONFLICT(symbol) DO UPDATE SET is_active=excluded.is_active
                """,
                (symbol, first_seen_at.isoformat(), int(is_active)),
            )
            await db.commit()

    async def get_contracts(self) -> List[Dict[str, Any]]:
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute("SELECT symbol, first_seen_at, is_active FROM contracts")
            rows = await cursor.fetchall()
        return [
            {
                "symbol": row[0],
                "first_seen_at": datetime.fromisoformat(row[1]),
                "is_active": bool(row[2]),
            }
            for row in rows
        ]

    async def get_contract(self, symbol: str) -> Optional[Dict[str, Any]]:
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                "SELECT symbol, first_seen_at, is_active FROM contracts WHERE symbol = ?", (symbol,)
            )
            row = await cursor.fetchone()
        if not row:
            return None
        return {"symbol": row[0], "first_seen_at": datetime.fromisoformat(row[1]), "is_active": bool(row[2])}

    async def add_signal(
        self,
        symbol: str,
        ts: datetime,
        signal_type: str,
        score: int,
        patterns: List[str],
        entry: Optional[float],
        stop: Optional[float],
        targets: Optional[List[float]],
    ) -> None:
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                """
                INSERT INTO signals (symbol, ts, type, score, patterns_json, entry, stop, targets_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    symbol,
                    ts.isoformat(),
                    signal_type,
                    score,
                    json.dumps(patterns),
                    entry,
                    stop,
                    json.dumps(targets) if targets else None,
                ),
            )
            await db.commit()

    async def recent_signals(self, limit: int = 50) -> List[Dict[str, Any]]:
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                "SELECT symbol, ts, type, score, patterns_json, entry, stop, targets_json FROM signals ORDER BY ts DESC LIMIT ?",
                (limit,),
            )
            rows = await cursor.fetchall()
        return [
            {
                "symbol": row[0],
                "ts": row[1],
                "type": row[2],
                "score": row[3],
                "patterns": json.loads(row[4]),
                "entry": row[5],
                "stop": row[6],
                "targets": json.loads(row[7]) if row[7] else None,
            }
            for row in rows
        ]

    async def last_signal_time(self, symbol: str) -> Optional[datetime]:
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                "SELECT ts FROM signals WHERE symbol = ? ORDER BY ts DESC LIMIT 1", (symbol,)
            )
            row = await cursor.fetchone()
        if not row:
            return None
        return datetime.fromisoformat(row[0])

    async def signals_last_hour(self) -> int:
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                "SELECT COUNT(*) FROM signals WHERE ts >= datetime('now', '-1 hour')"
            )
            row = await cursor.fetchone()
        return int(row[0]) if row else 0
