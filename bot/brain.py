"""Ботнинг «мияси»: серверда ўрнатилган Claude Code (`claude -p`), эганинг Claude обунаси билан."""
import asyncio
import json
import logging
import os
import re
import tempfile
from pathlib import Path

from . import config

log = logging.getLogger("brain")

ROLE_NAMES = {"customer": "Мижоз", "bot": "Дўкон", "owner": "Дўкон"}

BANNED = [
    "жоним", "азизим", "ҳурматли мижоз", "хурматли мижоз", "чегирма",
    "скидк", "дорогой", "дорогая", "уважаемый клиент",
]

EMOJI = re.compile(
    "[\U0001F000-\U0001FAFF\U00002600-\U000027BF\U0001F1E6-\U0001F1FF‍️]+"
)

HANDOFF_MARKERS = ["кейинроқ ёзаман", "кейинрок ёзаман", "позже напишу", "напишу позже"]


def load_persona(path: Path) -> str:
    """persona/zenix.md'дан «1. AI КЎРСАТМАСИ» бўлимини олади."""
    text = path.read_text(encoding="utf-8")
    match = re.search(r"##\s*1\..*?\n(.*?)\n---", text, re.S)
    return (match.group(1) if match else text).strip()


def is_russian(text: str) -> bool:
    low = text.lower()
    return bool(re.search("[ыэъ]", low)) and not re.search("[ўқғҳ]", low)


def fallback(sample: str) -> str:
    return "Позже напишу." if is_russian(sample) else "Кейинроқ ёзаман."


def is_handoff(reply: str) -> bool:
    low = reply.lower()
    return any(m in low for m in HANDOFF_MARKERS)


def clean(reply: str, sample: str) -> str:
    """Жавобни услуб қоидаларига келтиради; бузилса — «Кейинроқ ёзаман»."""
    reply = EMOJI.sub("", reply or "")
    lines = [ln.strip().strip('"«»') for ln in reply.splitlines() if ln.strip()]
    reply = " ".join(lines[:2]).strip()
    reply = re.sub(r"\s{2,}", " ", reply)
    if not reply or len(reply) > 300:
        return fallback(sample)
    low = reply.lower()
    if any(word in low for word in BANNED):
        return fallback(sample)
    return reply


def load_style(path: Path) -> str:
    """data/uslub.md — эски ёзишмалардан ўрганилган услуб (бўлса)."""
    if not path.exists():
        return ""
    text = path.read_text(encoding="utf-8").strip()
    return (
        "\n\nЭГАНИНГ ҲАҚИҚИЙ ЁЗИШМАЛАРИДАН ОЛИНГАН УСЛУБ ВА ЖАВОБЛАР.\n"
        "Худди шу одамдек ёз. Юқоридаги қоидаларга зид келса, юқоридаги қоидалар устун.\n\n"
        + text
    )


def load_notes(chan: str, uid: str) -> str:
    """data/mijozlar/<канал>_<id>.md — шу мижоз ҳақида олдинги қайдлар (бўлса)."""
    safe = "".join(ch for ch in uid if ch.isalnum())
    path = config.NOTES_DIR / f"{chan}_{safe}.md"
    return path.read_text(encoding="utf-8").strip() if path.exists() else ""


class Brain:
    def __init__(self):
        self.persona = load_persona(config.PERSONA_PATH) + load_style(config.STYLE_PATH)
        self.workdir = Path(tempfile.mkdtemp(prefix="zenix-brain-"))
        self.lock = asyncio.Semaphore(2)

    def build_prompt(self, history: list[tuple[str, str]], new: list[str], force_handoff: bool,
                     notes: str = "") -> str:
        parts = []
        if notes:
            parts += ["Бу мижоз ҳақида олдинги ёзишмалардан маълум (ўзинг эслаб тургандек ишлат, "
                      "«базада бор» дема):", notes, ""]
        parts.append("Суҳбат тарихи:")
        for role, text in history:
            parts.append(f"{ROLE_NAMES.get(role, role)}: {text}")
        parts.append("")
        parts.append("Мижознинг жавоб берилмаган хабарлари:")
        parts.extend(f"- {t}" for t in new)
        parts.append("")
        if force_handoff:
            parts.append(
                "Бу ҳолат эгага қолдирилади. Мижоз тилида фақат «Кейинроқ ёзаман» маъносидаги "
                "1 қисқа гап ёз (русча бўлса: «Позже напишу.»)."
            )
        parts.append(
            "Дўконнинг навбатдаги битта жавобини ёз. Фақат жавоб матни, изоҳсиз, қўштирноқсиз."
        )
        return "\n".join(parts)

    async def reply(self, history, new, force_handoff=False, notes: str = "") -> str | None:
        prompt = self.build_prompt(history, new, force_handoff, notes)
        cmd = [config.CLAUDE_BIN, "-p", prompt, "--system-prompt", self.persona,
               "--model", config.CLAUDE_MODEL, *config.CLAUDE_FLAGS]
        env = dict(os.environ)
        env.pop("ANTHROPIC_API_KEY", None)  # обуна ишлатилсин, пуллик API эмас
        async with self.lock:
            try:
                proc = await asyncio.create_subprocess_exec(
                    *cmd, cwd=self.workdir, env=env,
                    stdin=asyncio.subprocess.DEVNULL,
                    stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
                )
                out, err = await asyncio.wait_for(proc.communicate(), config.CLAUDE_TIMEOUT)
            except (asyncio.TimeoutError, FileNotFoundError) as exc:
                log.error("claude ишламади: %s", exc)
                return None
        if proc.returncode != 0:
            log.error("claude хатоси (%s): %s", proc.returncode, err.decode(errors="ignore")[:500])
            return None
        raw = out.decode(errors="ignore").strip()
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            return raw or None  # --output-format text бўлса
        if data.get("is_error"):
            log.error("claude is_error: %s", str(data)[:500])
            return None
        return data.get("result")
