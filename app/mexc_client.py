from __future__ import annotations

import asyncio
import logging
from datetime import datetime
from typing import Any, Dict, List, Optional

import httpx

logger = logging.getLogger(__name__)


class MexcClient:
    def __init__(self, base_url: str = "https://contract.mexc.com", timeout: float = 10.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self._client: Optional[httpx.AsyncClient] = None

    async def __aenter__(self) -> "MexcClient":
        self._client = httpx.AsyncClient(base_url=self.base_url, timeout=self.timeout)
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        if self._client:
            await self._client.aclose()

    async def _get(self, path: str, params: Optional[Dict[str, Any]] = None) -> Any:
        if not self._client:
            self._client = httpx.AsyncClient(base_url=self.base_url, timeout=self.timeout)
        for attempt in range(3):
            try:
                response = await self._client.get(path, params=params)
                response.raise_for_status()
                data = response.json()
                return data.get("data", data)
            except (httpx.HTTPError, ValueError) as exc:
                logger.warning("MEXC request failed (%s) attempt %s", exc, attempt + 1)
                await asyncio.sleep(1 + attempt)
        raise RuntimeError(f"Failed to fetch {path}")

    async def fetch_contracts(self) -> List[Dict[str, Any]]:
        data = await self._get("/api/v1/contract/detail")
        return [item for item in data if item.get("contract_type") == "PERPETUAL" and item.get("quote_currency") == "USDT"]

    async def fetch_tickers(self) -> List[Dict[str, Any]]:
        return await self._get("/api/v1/contract/ticker")

    async def fetch_kline(self, symbol: str, interval: str, limit: int = 200) -> List[Dict[str, Any]]:
        params = {"symbol": symbol, "interval": interval, "limit": limit}
        data = await self._get("/api/v1/contract/kline", params=params)
        candles = []
        for item in data:
            candles.append(
                {
                    "ts": datetime.fromtimestamp(item[0] / 1000),
                    "open": float(item[1]),
                    "high": float(item[2]),
                    "low": float(item[3]),
                    "close": float(item[4]),
                    "volume": float(item[5]),
                }
            )
        return candles

    async def fetch_funding_rate(self, symbol: str) -> Optional[float]:
        try:
            data = await self._get("/api/v1/contract/funding_rate", params={"symbol": symbol})
            return float(data.get("funding_rate"))
        except Exception:  # noqa: BLE001
            logger.info("Funding rate unavailable for %s", symbol)
            return None

    async def fetch_open_interest(self, symbol: str) -> Optional[float]:
        try:
            data = await self._get("/api/v1/contract/open_interest", params={"symbol": symbol})
            return float(data.get("open_interest"))
        except Exception:  # noqa: BLE001
            logger.info("Open interest unavailable for %s", symbol)
            return None
