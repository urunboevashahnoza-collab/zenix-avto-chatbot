"""Ишга тушириш: python -m bot.main"""
import asyncio
import logging
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI

from . import config
from .brain import Brain
from .core import Core
from .meta import Instagram, WhatsApp, router
from .store import Store
from .telegram import Telegram

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
log = logging.getLogger("main")


def build() -> FastAPI:
    store = Store(config.DB_PATH)
    core = Core(store, Brain())
    tasks: list[asyncio.Task] = []

    tg = Telegram(config.TELEGRAM_BOT_TOKEN, core) if config.TELEGRAM_BOT_TOKEN else None
    ig = Instagram(core) if config.IG_ACCESS_TOKEN and config.IG_APP_SECRET else None
    wa = WhatsApp(core) if config.WA_ACCESS_TOKEN and config.WA_PHONE_NUMBER_ID and config.WA_APP_SECRET else None

    if tg:
        core.channels["tg"] = tg
        core.notify_owner = tg.notify_owner
    if ig:
        core.channels["ig"] = ig
    if wa:
        core.channels["wa"] = wa
    log.info("Уланган каналлар: %s", ", ".join(sorted(core.channels)) or "йўқ")

    @asynccontextmanager
    async def lifespan(_app):
        if tg:
            tasks.append(asyncio.create_task(tg.run()))
        if ig:
            tasks.append(asyncio.create_task(ig.refresh_token_forever()))
        yield
        for t in tasks:
            t.cancel()

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    app.include_router(router(core, ig, wa))
    app.state.core = core
    return app


def main() -> None:
    uvicorn.run(build(), host=config.HOST, port=config.PORT, log_level="info")


if __name__ == "__main__":
    main()
