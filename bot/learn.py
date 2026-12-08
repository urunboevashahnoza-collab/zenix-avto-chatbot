"""Эски ёзишмаларни (Telegram, Instagram, WhatsApp экспорти) ўқиб, Claude таҳлил қилиши учун тайёрлайди.

Ишлатиш:
    uv run python -m bot.learn data/imports
    uv run python -m bot.learn data/imports --me "Шаҳноза" --me "ZENIX"

Натижа (ҳаммаси data/ ичида, GitHub'га тушмайди):
    data/learn/suhbatlar.txt        — ҳамма суҳбатлар «Мижоз / Мен» кўринишида (таҳлил учун)
    data/learn/mijozlar/<key>.txt   — бот таний оладиган мижозларнинг алоҳида тарихи
                                      (tg_<user_id>, wa_<рақам>)
    data/learn/hisobot.txt          — нечта чат, нечта хабар, ким «Мен» деб топилди
"""
import argparse
import json
import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from . import config

MAX_PER_CHAT = 60          # ҳар чатдан охирги N хабар
MAX_TOTAL_CHARS = 600_000  # suhbatlar.txt ҳажми чегараси


@dataclass
class Chat:
    chan: str                      # tg / ig / wa
    title: str
    key: str = ""                  # бот таний оладиган калит (tg_123, wa_998901234567) ёки ""
    msgs: list[tuple[str, str]] = field(default_factory=list)  # (жўнатувчи, матн)


# ---------- Telegram (Telegram Desktop → Export chat history → JSON) ----------
def _tg_text(value) -> str:
    if isinstance(value, str):
        return value
    if isinstance(value, list):
        return "".join(v if isinstance(v, str) else v.get("text", "") for v in value)
    return ""


def parse_telegram(path: Path) -> list[Chat]:
    data = json.loads(path.read_text(encoding="utf-8"))
    raw_chats = data.get("chats", {}).get("list") if "chats" in data else [data]
    chats = []
    for rc in raw_chats or []:
        if rc.get("type") not in (None, "personal_chat"):
            continue  # гуруҳ ва каналлар керак эмас
        chat = Chat("tg", rc.get("name") or "Telegram")
        if rc.get("id"):
            chat.key = f"tg_{rc['id']}"
        for m in rc.get("messages", []):
            if m.get("type") != "message":
                continue
            text = _tg_text(m.get("text")).strip()
            if not text:
                if m.get("media_type") in ("voice_message", "audio_file"):
                    text = "[овозли хабар]"
                elif m.get("photo") or m.get("media_type"):
                    text = "[расм/файл]"
            if text:
                chat.msgs.append((m.get("from") or str(m.get("from_id")), text))
        if chat.msgs:
            chats.append(chat)
    return chats


# ---------- Instagram (Скачать информацию → Сообщения → JSON) ----------
def _fix(s: str) -> str:
    try:
        return s.encode("latin-1").decode("utf-8")
    except (UnicodeEncodeError, UnicodeDecodeError):
        return s


def parse_instagram(path: Path) -> list[Chat]:
    data = json.loads(path.read_text(encoding="utf-8"))
    title = _fix(data.get("title") or "Instagram")
    chat = Chat("ig", title)
    for m in reversed(data.get("messages", [])):  # Instagram янгисини биринчи беради
        text = _fix(m.get("content") or "").strip()
        if not text:
            text = "[овозли хабар]" if m.get("audio_files") else ("[расм/видео]" if m.get("photos") or m.get("videos") else "")
        if text:
            chat.msgs.append((_fix(m.get("sender_name", "")), text))
    return [chat] if chat.msgs else []


# ---------- WhatsApp (чат → Экспорт чата → .txt) ----------
WA_LINE = re.compile(
    r"^\[?(\d{1,2}[./]\d{1,2}[./]\d{2,4}),?\s+(\d{1,2}:\d{2}(?::\d{2})?)\]?\s*[-–]?\s*([^:]+?):\s(.*)$"
)


def parse_whatsapp(path: Path) -> list[Chat]:
    chat = Chat("wa", path.stem.replace("WhatsApp Chat with ", "").replace("Чат WhatsApp с ", ""))
    for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = line.replace("‎", "").strip()
        m = WA_LINE.match(line)
        if m:
            text = m.group(4).strip()
            if "<Media omitted>" in text or "<Без медиафайлов>" in text:
                text = "[расм/файл]"
            chat.msgs.append((m.group(3).strip(), text))
        elif chat.msgs and line:
            sender, text = chat.msgs[-1]
            chat.msgs[-1] = (sender, text + "\n" + line)
    return [chat] if chat.msgs else []


def phone_key(name: str) -> str:
    digits = re.sub(r"\D", "", name)
    return f"wa_{digits}" if len(digits) >= 9 and re.fullmatch(r"[\d\s+()-]+", name) else ""


# ---------- умумий ----------
def collect(folder: Path) -> list[Chat]:
    chats: list[Chat] = []
    for path in sorted(folder.rglob("*")):
        if not path.is_file():
            continue
        try:
            if path.suffix == ".txt":
                head = path.read_text(encoding="utf-8", errors="ignore")[:2000]
                head = head.replace("‎", "").lstrip("﻿")
                if any(WA_LINE.match(ln.strip()) for ln in head.splitlines()[:5]):
                    chats += parse_whatsapp(path)
            elif path.suffix == ".json":
                head = path.read_text(encoding="utf-8", errors="ignore")[:4000]
                if '"participants"' in head and '"sender_name"' in head:
                    chats += parse_instagram(path)
                elif '"messages"' in head or '"chats"' in head:
                    chats += parse_telegram(path)
        except Exception as exc:  # бузуқ файл бутун ишни тўхтатмасин
            print(f"Ўтказиб юборилди: {path} ({exc})")
    return chats


def detect_owner(chats: list[Chat], given: list[str]) -> set[str]:
    if given:
        return set(given)
    # эга деярли ҳар бир чатда қатнашади
    presence = Counter()
    for c in chats:
        for sender in {s for s, _ in c.msgs}:
            presence[sender] += 1
    if not presence:
        return set()
    top, count = presence.most_common(1)[0]
    return {top} if count >= max(2, len(chats) // 2) else set()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("folder", type=Path)
    ap.add_argument("--me", action="append", default=[], help="эганинг экспортдаги исми (бир неча марта бериш мумкин)")
    args = ap.parse_args()

    chats = collect(args.folder)
    owner = detect_owner(chats, args.me)
    out = config.DATA_DIR / "learn"
    (out / "mijozlar").mkdir(parents=True, exist_ok=True)

    for c in chats:
        if c.chan == "wa" and not c.key:
            others = {s for s, _ in c.msgs if s not in owner}
            if len(others) == 1:
                c.key = phone_key(next(iter(others)))

    chats.sort(key=lambda c: len(c.msgs), reverse=True)
    total, blocks, own_msgs = 0, [], 0
    for c in chats:
        lines = []
        for sender, text in c.msgs[-MAX_PER_CHAT:]:
            who = "Мен" if sender in owner else "Мижоз"
            own_msgs += who == "Мен"
            lines.append(f"{who}: {text}")
        block = f"=== [{c.chan}] чат ({len(c.msgs)} хабар){' ' + c.key if c.key else ''}\n" + "\n".join(lines)
        if c.key:
            (out / "mijozlar" / f"{c.key}.txt").write_text(block, encoding="utf-8")
        if total + len(block) <= MAX_TOTAL_CHARS:
            blocks.append(block)
            total += len(block)
    (out / "suhbatlar.txt").write_text("\n\n".join(blocks), encoding="utf-8")

    report = (
        f"Чатлар: {len(chats)} (Telegram {sum(c.chan == 'tg' for c in chats)}, "
        f"Instagram {sum(c.chan == 'ig' for c in chats)}, WhatsApp {sum(c.chan == 'wa' for c in chats)})\n"
        f"«Мен» деб топилган: {', '.join(sorted(owner)) or 'ТОПИЛМАДИ — --me билан исмни беринг'}\n"
        f"Эганинг хабарлари (таҳлилга тушгани): {own_msgs}\n"
        f"Бот таний оладиган мижозлар: {sum(bool(c.key) for c in chats)}\n"
        f"suhbatlar.txt: {total} белги, {len(blocks)} та чат\n"
    )
    (out / "hisobot.txt").write_text(report, encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()
