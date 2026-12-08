"""Суҳбат тарихи, пауза ва созламаларни SQLite'да сақлаш."""
import sqlite3
import time
from pathlib import Path


class Store:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.executescript(
            """
            CREATE TABLE IF NOT EXISTS msgs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                chan TEXT, uid TEXT, role TEXT, text TEXT, ts REAL
            );
            CREATE INDEX IF NOT EXISTS msgs_key ON msgs(chan, uid, id);
            CREATE TABLE IF NOT EXISTS pause (chan TEXT, uid TEXT, until REAL, PRIMARY KEY (chan, uid));
            CREATE TABLE IF NOT EXISTS kv (k TEXT PRIMARY KEY, v TEXT);
            """
        )
        self.db.commit()

    # role: "customer", "bot" ёки "owner"
    def add(self, chan: str, uid: str, role: str, text: str) -> None:
        self.db.execute(
            "INSERT INTO msgs (chan, uid, role, text, ts) VALUES (?, ?, ?, ?, ?)",
            (chan, uid, role, text, time.time()),
        )
        self.db.commit()

    def history(self, chan: str, uid: str, limit: int) -> list[tuple[str, str]]:
        rows = self.db.execute(
            "SELECT role, text FROM msgs WHERE chan=? AND uid=? ORDER BY id DESC LIMIT ?",
            (chan, uid, limit),
        ).fetchall()
        return list(reversed(rows))

    def pending(self, chan: str, uid: str) -> list[str]:
        """Охирги жавобдан кейин мижоз ёзган хабарлар."""
        rows = self.db.execute(
            "SELECT role, text FROM msgs WHERE chan=? AND uid=? ORDER BY id DESC LIMIT 50",
            (chan, uid),
        ).fetchall()
        out = []
        for role, text in rows:
            if role != "customer":
                break
            out.append(text)
        return list(reversed(out))

    def pause(self, chan: str, uid: str, minutes: int) -> None:
        self.db.execute(
            "INSERT OR REPLACE INTO pause (chan, uid, until) VALUES (?, ?, ?)",
            (chan, uid, time.time() + minutes * 60),
        )
        self.db.commit()

    def is_paused(self, chan: str, uid: str) -> bool:
        row = self.db.execute("SELECT until FROM pause WHERE chan=? AND uid=?", (chan, uid)).fetchone()
        return bool(row and row[0] > time.time())

    def get(self, key: str, default: str = "") -> str:
        row = self.db.execute("SELECT v FROM kv WHERE k=?", (key,)).fetchone()
        return row[0] if row else default

    def set(self, key: str, value: str) -> None:
        self.db.execute("INSERT OR REPLACE INTO kv (k, v) VALUES (?, ?)", (key, value))
        self.db.commit()
