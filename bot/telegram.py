"""Telegram бот (BotFather): мижозлар билан суҳбат ва эгага хабарномалар."""
import asyncio
import logging
import re

import httpx

from . import config
from .core import Core

log = logging.getLogger("telegram")

TAG = re.compile(r"#(tg|ig|wa):(\S+)")

HELP = (
    "Буйруқлар:\n"
    "/off — ботни ҳамма жойда тўхтатиш\n"
    "/on — қайта ёқиш\n"
    "/status — ҳолат\n"
    "Хабарномага Reply қилиб ёзсангиз — мижозга сизнинг номингиздан кетади, бот 30 дақиқа жим туради."
)


class Telegram:
    def __init__(self, token: str, core: Core):
        self.api = f"https://api.telegram.org/bot{token}"
        self.file_api = f"https://api.telegram.org/file/bot{token}"
        self.core = core
        self.client = httpx.AsyncClient(timeout=70)
        self.offset = 0

    async def call(self, method: str, **params):
        resp = await self.client.post(f"{self.api}/{method}", json=params)
        data = resp.json()
        if not data.get("ok"):
            raise RuntimeError(f"Telegram {method}: {data.get('description')}")
        return data["result"]

    async def send(self, uid: str, text: str) -> None:
        await self.call("sendMessage", chat_id=int(uid), text=text)

    async def notify_owner(self, text: str) -> None:
        if config.OWNER_TELEGRAM_ID:
            await self.call("sendMessage", chat_id=int(config.OWNER_TELEGRAM_ID), text=text)

    async def download(self, file_id: str) -> bytes:
        info = await self.call("getFile", file_id=file_id)
        resp = await self.client.get(f"{self.file_api}/{info['file_path']}")
        resp.raise_for_status()
        return resp.content

    async def run(self) -> None:
        log.info("Telegram polling бошланди")
        while True:
            try:
                updates = await self.call(
                    "getUpdates", offset=self.offset, timeout=50, allowed_updates=["message"]
                )
                for upd in updates:
                    self.offset = upd["update_id"] + 1
                    asyncio.create_task(self.handle(upd.get("message") or {}))
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                log.error("polling хатоси: %s", exc)
                await asyncio.sleep(5)

    async def handle(self, msg: dict) -> None:
        try:
            chat = msg.get("chat") or {}
            user = msg.get("from") or {}
            if chat.get("type") != "private" or user.get("is_bot"):
                return  # гуруҳ ва каналларга жавоб йўқ
            uid = str(chat["id"])
            text = (msg.get("text") or "").strip()

            if text == "/myid":
                await self.send(uid, f"Сизнинг ID: {uid}")
                return
            if config.OWNER_TELEGRAM_ID and uid == config.OWNER_TELEGRAM_ID:
                await self.owner(msg, text)
                return
            if text.startswith("/start"):
                if self.core.enabled() and self.core.working_now():
                    await self.send(uid, "Саволингизни ёзинг.")
                return

            name = " ".join(filter(None, [user.get("first_name"), user.get("last_name")]))
            voice = msg.get("voice") or msg.get("audio")
            if voice:
                audio = await self.download(voice["file_id"])
                await self.core.incoming("tg", uid, name, audio=audio)
            elif text:
                await self.core.incoming("tg", uid, name, text=text)
            elif msg.get("photo") or msg.get("video") or msg.get("document"):
                caption = msg.get("caption") or ""
                await self.core.incoming("tg", uid, name, text=f"[расм/файл юборди] {caption}".strip())
        except Exception:
            log.exception("хабарни ишлашда хато")

    async def owner(self, msg: dict, text: str) -> None:
        uid = str(msg["chat"]["id"])
        if text == "/off":
            self.core.store.set("enabled", "0")
            await self.send(uid, "Бот тўхтатилди. Ёқиш: /on")
        elif text == "/on":
            self.core.store.set("enabled", "1")
            await self.send(uid, "Бот ёқилди.")
        elif text == "/status":
            state = "ёқилган" if self.core.enabled() else "тўхтатилган"
            hours = "иш вақти" if self.core.working_now() else "иш вақтидан ташқари"
            chans = ", ".join(sorted(self.core.channels)) or "йўқ"
            await self.send(uid, f"Бот {state}, ҳозир {hours}. Каналлар: {chans}")
        elif msg.get("reply_to_message") and text:
            match = TAG.search(msg["reply_to_message"].get("text") or "")
            if not match:
                await self.send(uid, "Қайси мижозга эканини топмадим. Хабарномага Reply қилинг.")
                return
            try:
                await self.core.owner_reply(match.group(1), match.group(2), text)
                await self.send(uid, "Юборилди.")
            except Exception as exc:
                await self.send(uid, f"Юборилмади: {exc}")
        else:
            await self.send(uid, HELP)
