"""Созламалар: ҳаммаси .env файлидан ўқилади."""
import os
import shlex
from datetime import time
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")


def _get(name: str, default: str = "") -> str:
    return os.getenv(name, default).strip()


def _time(value: str) -> time:
    hours, minutes = value.split(":")
    return time(int(hours), int(minutes))


# Умумий
TZ = _get("TZ_NAME", "Asia/Tashkent")
WORK_START = _time(_get("WORK_START", "09:00"))
WORK_END = _time(_get("WORK_END", "22:00"))
DEBOUNCE_SECONDS = float(_get("DEBOUNCE_SECONDS", "20"))
OWNER_PAUSE_MINUTES = int(_get("OWNER_PAUSE_MINUTES", "30"))
HISTORY_LIMIT = int(_get("HISTORY_LIMIT", "12"))
DB_PATH = Path(_get("DB_PATH", str(ROOT / "data" / "zenix.db")))
PERSONA_PATH = Path(_get("PERSONA_PATH", str(ROOT / "persona" / "zenix.md")))
# Эски ёзишмалардан ўрганилган услуб ва мижозлар ҳақидаги қайдлар (фақат серверда, GitHub'га тушмайди)
DATA_DIR = Path(_get("DATA_DIR", str(ROOT / "data")))
STYLE_PATH = DATA_DIR / "uslub.md"
NOTES_DIR = DATA_DIR / "mijozlar"

# Claude (обуна орқали, API калитсиз)
CLAUDE_BIN = _get("CLAUDE_BIN", "claude")
CLAUDE_MODEL = _get("CLAUDE_MODEL", "sonnet")
CLAUDE_FLAGS = shlex.split(_get("CLAUDE_FLAGS", '--output-format json --tools ""'))
CLAUDE_TIMEOUT = float(_get("CLAUDE_TIMEOUT", "90"))

# Telegram
TELEGRAM_BOT_TOKEN = _get("TELEGRAM_BOT_TOKEN")
OWNER_TELEGRAM_ID = _get("OWNER_TELEGRAM_ID")

# Meta (Instagram ва WhatsApp)
GRAPH_VERSION = _get("GRAPH_VERSION", "v23.0")
META_VERIFY_TOKEN = _get("META_VERIFY_TOKEN")
IG_ACCESS_TOKEN = _get("IG_ACCESS_TOKEN")
IG_APP_SECRET = _get("IG_APP_SECRET")
WA_ACCESS_TOKEN = _get("WA_ACCESS_TOKEN")
WA_PHONE_NUMBER_ID = _get("WA_PHONE_NUMBER_ID")
WA_APP_SECRET = _get("WA_APP_SECRET")

# Овоз (ихтиёрий)
ELEVENLABS_API_KEY = _get("ELEVENLABS_API_KEY")
STT_MODEL = _get("STT_MODEL", "scribe_v1")

# Веб-сервер
HOST = _get("HOST", "127.0.0.1")
PORT = int(_get("PORT", "8000"))
