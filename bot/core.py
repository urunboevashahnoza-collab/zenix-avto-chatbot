"""Умумий мантиқ: ҳамма каналлар (Telegram, Instagram, WhatsApp) шу ердан ўтади."""
import asyncio
import logging
from datetime import datetime
from typing import Awaitable, Callable, Protocol
from zoneinfo import ZoneInfo

from . import config
from .brain import Brain, clean, fallback, is_handoff, load_notes
from .store import Store
from .stt import transcribe

log = logging.getLogger("core")

ESCALATE = [
    "тўлов", "тулов", "оплат", "перевод", "пул ўтказ", "пул утказ", "ўтказдим", "утказдим",
    "возврат", "қайтар", "кайтар", "брак", "шикоят", "жалоб", "алмаштир", "обмен",
]

CHANNEL_NAMES = {"tg": "Telegram", "ig": "Instagram", "wa": "WhatsApp"}


class Sender(Protocol):
    async def send(self, uid: str, text: str) -> None: ...


class Core:
    def __init__(self, store: Store, brain: Brain):
        self.store = store
        self.brain = brain
        self.channels: dict[str, Sender] = {}
        self.notify_owner: Callable[[str], Awaitable[None]] | None = None
        self.names: dict[tuple[str, str], str] = {}
        self.timers: dict[tuple[str, str], asyncio.Task] = {}

    # --- ҳолатлар ---
    def enabled(self) -> bool:
        return self.store.get("enabled", "1") == "1"

    def working_now(self, now: datetime | None = None) -> bool:
        now = now or datetime.now(ZoneInfo(config.TZ))
        return config.WORK_START <= now.time() < config.WORK_END

    # --- кирувчи хабар ---
    async def incoming(self, chan: str, uid: str, name: str = "", text: str | None = None,
                       audio: bytes | None = None, audio_name: str = "voice.ogg") -> None:
        key = (chan, uid)
        if name:
            self.names[key] = name
        if audio is not None and not text:
            text = await transcribe(audio, audio_name)
            if text is None:
                self.store.add(chan, uid, "customer", "[овозли хабар, матнга айланмади]")
                if self._may_answer(chan, uid):
                    reply = "Матн билан ёзиб юборинг."
                    await self._send(chan, uid, reply)
                    await self._alert(chan, uid, "овозли хабар тушунилмади", "[овоз]")
                return
            text = f"[овозли хабар] {text}"
        if not text:
            return
        self.store.add(chan, uid, "customer", text)
        if not self._may_answer(chan, uid):
            return
        old = self.timers.pop(key, None)
        if old:
            old.cancel()
        self.timers[key] = asyncio.create_task(self._later(chan, uid))

    def _may_answer(self, chan: str, uid: str) -> bool:
        return self.enabled() and self.working_now() and not self.store.is_paused(chan, uid)

    async def _later(self, chan: str, uid: str) -> None:
        try:
            await asyncio.sleep(config.DEBOUNCE_SECONDS)
        except asyncio.CancelledError:
            return
        self.timers.pop((chan, uid), None)
        try:
            await self.respond(chan, uid)
        except Exception:
            log.exception("жавоб беришда хато")

    async def respond(self, chan: str, uid: str) -> str | None:
        if not self._may_answer(chan, uid):
            return None
        new = self.store.pending(chan, uid)
        if not new:
            return None
        sample = " ".join(new)
        force = any(word in sample.lower() for word in ESCALATE)
        history = self.store.history(chan, uid, config.HISTORY_LIMIT + len(new))[: -len(new)]
        raw = await self.brain.reply(history, new, force_handoff=force, notes=load_notes(chan, uid))
        if raw is None:
            reply, reason = fallback(sample), "Claude жавоб бера олмади (лимит ёки хато)"
        else:
            reply = clean(raw, sample)
            reason = "тўлов/шикоят/қайтариш" if force else ("бот жавобини билмади" if is_handoff(reply) else "")
        if force and not is_handoff(reply):
            reply = fallback(sample)
        if self.store.is_paused(chan, uid):  # бу орада эга ўзи ёзган бўлса
            return None
        await self._send(chan, uid, reply)
        if reason:
            await self._alert(chan, uid, reason, sample)
        return reply

    # --- эга ---
    async def owner_reply(self, chan: str, uid: str, text: str) -> None:
        sender = self.channels.get(chan)
        if not sender:
            raise ValueError(f"{chan} канали уланмаган")
        await sender.send(uid, text)
        self.store.add(chan, uid, "owner", text)
        self.store.pause(chan, uid, config.OWNER_PAUSE_MINUTES)

    def owner_echo(self, chan: str, uid: str, text: str = "") -> None:
        """Эга телефондан ўзи ёзди — бот шу мижоз билан жим туради."""
        if text:
            self.store.add(chan, uid, "owner", text)
        self.store.pause(chan, uid, config.OWNER_PAUSE_MINUTES)
        task = self.timers.pop((chan, uid), None)
        if task:
            task.cancel()

    # --- ёрдамчилар ---
    async def _send(self, chan: str, uid: str, text: str) -> None:
        sender = self.channels.get(chan)
        if not sender:
            log.error("%s канали уланмаган", chan)
            return
        await sender.send(uid, text)
        self.store.add(chan, uid, "bot", text)

    async def _alert(self, chan: str, uid: str, reason: str, last: str) -> None:
        if not self.notify_owner:
            return
        name = self.names.get((chan, uid), "")
        msg = (
            f"[{CHANNEL_NAMES.get(chan, chan)}] {name} ({uid})\n"
            f"Сабаб: {reason}\n"
            f"Хабар: {last[:500]}\n\n"
            f"Жавоб бериш учун шу хабарга Reply қилиб ёзинг.\n"
            f"#{chan}:{uid}"
        )
        try:
            await self.notify_owner(msg)
        except Exception:
            log.exception("эгага хабар юборилмади")
