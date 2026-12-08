"""Instagram ва WhatsApp (Meta расмий API) webhook'лари."""
import asyncio
import hashlib
import hmac
import logging

import httpx
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse, PlainTextResponse

from . import config
from .core import Core

log = logging.getLogger("meta")


def check_signature(body: bytes, header: str, secret: str) -> bool:
    if not secret:
        return False
    expected = "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, header or "")


class Instagram:
    def __init__(self, core: Core):
        self.core = core
        self.client = httpx.AsyncClient(timeout=30)

    @property
    def token(self) -> str:
        return self.core.store.get("ig_token") or config.IG_ACCESS_TOKEN

    async def send(self, uid: str, text: str) -> None:
        resp = await self.client.post(
            f"https://graph.instagram.com/{config.GRAPH_VERSION}/me/messages",
            headers={"Authorization": f"Bearer {self.token}"},
            json={"recipient": {"id": uid}, "message": {"text": text}},
        )
        if resp.status_code >= 400:
            log.error("Instagram send %s: %s", resp.status_code, resp.text[:300])

    async def refresh_token_forever(self) -> None:
        """Instagram токени 60 кунда эскиради — ҳар 7 кунда янгиланади."""
        while True:
            try:
                resp = await self.client.get(
                    "https://graph.instagram.com/refresh_access_token",
                    params={"grant_type": "ig_refresh_token", "access_token": self.token},
                )
                if resp.status_code == 200 and resp.json().get("access_token"):
                    self.core.store.set("ig_token", resp.json()["access_token"])
                    log.info("Instagram токени янгиланди")
                else:
                    log.error("Instagram токенини янгилаб бўлмади: %s", resp.text[:300])
            except Exception as exc:
                log.error("токен янгилаш хатоси: %s", exc)
            await asyncio.sleep(7 * 24 * 3600)

    async def handle(self, data: dict) -> None:
        for entry in data.get("entry", []):
            own_id = str(entry.get("id", ""))
            for ev in entry.get("messaging", []):
                msg = ev.get("message") or {}
                sender = str((ev.get("sender") or {}).get("id", ""))
                recipient = str((ev.get("recipient") or {}).get("id", ""))
                if not msg:
                    continue
                if msg.get("is_echo") or sender == own_id:
                    # эга ўзи Instagram иловасидан ёзди
                    if not self._is_bot_echo(recipient, msg.get("text") or ""):
                        self.core.owner_echo("ig", recipient, msg.get("text") or "")
                    continue
                text = msg.get("text")
                audio = None
                for att in msg.get("attachments") or []:
                    if att.get("type") == "audio":
                        url = (att.get("payload") or {}).get("url")
                        if url:
                            r = await self.client.get(url)
                            audio = r.content if r.status_code == 200 else None
                    elif not text:
                        text = "[расм/видео юборди]"
                await self.core.incoming("ig", sender, "", text=text, audio=audio, audio_name="voice.mp4")

    def _is_bot_echo(self, uid: str, text: str) -> bool:
        last = self.core.store.history("ig", uid, 1)
        return bool(last and last[0][0] in ("bot", "owner") and last[0][1] == text)


class WhatsApp:
    def __init__(self, core: Core):
        self.core = core
        self.client = httpx.AsyncClient(timeout=30)
        self.base = f"https://graph.facebook.com/{config.GRAPH_VERSION}"
        self.headers = {"Authorization": f"Bearer {config.WA_ACCESS_TOKEN}"}

    async def send(self, uid: str, text: str) -> None:
        resp = await self.client.post(
            f"{self.base}/{config.WA_PHONE_NUMBER_ID}/messages",
            headers=self.headers,
            json={"messaging_product": "whatsapp", "to": uid, "type": "text", "text": {"body": text}},
        )
        if resp.status_code >= 400:
            log.error("WhatsApp send %s: %s", resp.status_code, resp.text[:300])

    async def media(self, media_id: str) -> bytes | None:
        info = await self.client.get(f"{self.base}/{media_id}", headers=self.headers)
        if info.status_code != 200:
            return None
        file = await self.client.get(info.json()["url"], headers=self.headers)
        return file.content if file.status_code == 200 else None

    async def handle(self, data: dict) -> None:
        for entry in data.get("entry", []):
            for change in entry.get("changes", []):
                value = change.get("value") or {}
                field = change.get("field")
                if field == "smb_message_echoes":
                    # эга WhatsApp Business иловасидан ўзи ёзди (coexistence)
                    for echo in value.get("message_echoes", []):
                        body = (echo.get("text") or {}).get("body", "")
                        self.core.owner_echo("wa", str(echo.get("to", "")), body)
                    continue
                if field != "messages":
                    continue
                names = {c.get("wa_id"): (c.get("profile") or {}).get("name", "")
                         for c in value.get("contacts", [])}
                for msg in value.get("messages", []):
                    uid = str(msg.get("from", ""))
                    kind = msg.get("type")
                    text, audio = None, None
                    if kind == "text":
                        text = (msg.get("text") or {}).get("body")
                    elif kind in ("audio", "voice"):
                        audio = await self.media((msg.get(kind) or {}).get("id", ""))
                        if audio is None:
                            audio = b""
                    else:
                        caption = (msg.get(kind) or {}).get("caption", "") if isinstance(msg.get(kind), dict) else ""
                        text = f"[{kind} юборди] {caption}".strip()
                    await self.core.incoming("wa", uid, names.get(uid, ""), text=text, audio=audio)


PRIVACY = """<!doctype html><html lang="uz"><meta charset="utf-8"><title>ZENIX — Махфийлик сиёсати</title>
<body style="font-family:sans-serif;max-width:720px;margin:40px auto;line-height:1.5">
<h1>ZENIX — Махфийлик сиёсати</h1>
<p>ZENIX оёқ кийим дўкони Instagram, WhatsApp ва Telegram орқали юборилган хабарларни фақат
мижозларга жавоб бериш учун ишлатади. Хабарлар ва исмингиз дўкон серверида сақланади,
учинчи шахсларга сотилмайди ва реклама учун берилмайди. Жавоблар сунъий интеллект (Claude) ёрдамида
тайёрланиши мумкин. Маълумотларингизни ўчиришни сўраш учун дўконга шу каналлардан бирида ёзинг.</p>
</body></html>"""


def router(core: Core, instagram: Instagram | None, whatsapp: WhatsApp | None) -> APIRouter:
    r = APIRouter()

    @r.get("/privacy", response_class=HTMLResponse)
    async def privacy():
        return PRIVACY

    @r.get("/health")
    async def health():
        return {"ok": True, "channels": sorted(core.channels)}

    @r.get("/webhook/{platform}")
    async def verify(platform: str, request: Request):
        q = request.query_params
        if q.get("hub.mode") == "subscribe" and config.META_VERIFY_TOKEN and \
                q.get("hub.verify_token") == config.META_VERIFY_TOKEN:
            return PlainTextResponse(q.get("hub.challenge", ""))
        raise HTTPException(403)

    @r.post("/webhook/instagram")
    async def ig_hook(request: Request):
        body = await request.body()
        if not instagram or not check_signature(body, request.headers.get("x-hub-signature-256", ""),
                                                config.IG_APP_SECRET):
            raise HTTPException(403)
        asyncio.create_task(_safe(instagram.handle(await request.json())))
        return {"ok": True}

    @r.post("/webhook/whatsapp")
    async def wa_hook(request: Request):
        body = await request.body()
        if not whatsapp or not check_signature(body, request.headers.get("x-hub-signature-256", ""),
                                               config.WA_APP_SECRET):
            raise HTTPException(403)
        asyncio.create_task(_safe(whatsapp.handle(await request.json())))
        return {"ok": True}

    return r


async def _safe(coro) -> None:
    try:
        await coro
    except Exception:
        log.exception("webhook'ни ишлашда хато")
