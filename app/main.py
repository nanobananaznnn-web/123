from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager
from datetime import datetime

from fastapi import FastAPI

from app.config import config_to_dict, load_config
from app.scanner import Scanner
from app.signal_sender import TelegramSender
from app.storage import Storage

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    handlers=[logging.StreamHandler(), logging.FileHandler("app.log")],
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    config = load_config()
    storage = Storage()
    await storage.init()
    sender = TelegramSender(config.telegram.get("token", ""), config.telegram.get("chat_id", ""))
    scanner = Scanner(config, storage, sender)
    task = asyncio.create_task(scanner.run())
    app.state.config = config
    app.state.storage = storage
    app.state.scanner = scanner
    app.state.task = task
    yield
    task.cancel()


app = FastAPI(lifespan=lifespan)


@app.get("/health")
async def health() -> dict:
    return {"ok": True, "ts": datetime.utcnow().isoformat()}


@app.get("/status")
async def status() -> dict:
    scanner = app.state.scanner
    storage = app.state.storage
    metrics = await scanner.metrics()
    return {
        "contracts": metrics.get("contracts", 0),
        "candidates": metrics.get("candidates", 0),
        "signals_last_hour": await storage.signals_last_hour(),
        "config": config_to_dict(app.state.config),
    }


@app.get("/signals/recent")
async def recent_signals() -> dict:
    storage = app.state.storage
    return {"signals": await storage.recent_signals()}
