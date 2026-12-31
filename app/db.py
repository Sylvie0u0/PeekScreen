"""SQLite：消息表（带附件）+ key/value 表（放设置）。"""
from __future__ import annotations

import json
import sqlite3
import threading
from datetime import datetime, timezone

from . import config

_lock = threading.RLock()
_conn: sqlite3.Connection | None = None

SCHEMA = """
CREATE TABLE IF NOT EXISTS kv (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS messages (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    role        TEXT NOT NULL,                 -- 'user' 她 | 'assistant' 他 | 'note' 系统小字
    content     TEXT NOT NULL DEFAULT '',
    attachments TEXT,                          -- JSON，比如 [{"type": "image", "url": …}, {"type": "checkup"}]
    created_at  TEXT NOT NULL
);
"""


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def conn() -> sqlite3.Connection:
    global _conn
    if _conn is None:
        config.DATA.mkdir(parents=True, exist_ok=True)
        _conn = sqlite3.connect(config.DB_PATH, check_same_thread=False)
        _conn.row_factory = sqlite3.Row
        _conn.execute("PRAGMA journal_mode=WAL")
    return _conn


def init() -> None:
    with _lock:
        conn().executescript(SCHEMA)
        conn().commit()


def get_kv(key: str, default: str | None = None) -> str | None:
    with _lock:
        r = conn().execute("SELECT value FROM kv WHERE key = ?", (key,)).fetchone()
    return r[0] if r else default


def set_kv(key: str, value: str) -> None:
    with _lock:
        conn().execute("INSERT INTO kv VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value", (key, value))
        conn().commit()


def _row(r) -> dict:
    d = dict(r)
    d["attachments"] = json.loads(d["attachments"]) if d.get("attachments") else []
    return d


def add_message(role: str, content: str, attachments: list | None = None) -> dict:
    with _lock:
        cur = conn().execute("INSERT INTO messages (role, content, attachments, created_at) VALUES (?, ?, ?, ?)",
                             (role, content, json.dumps(attachments, ensure_ascii=False) if attachments else None, now_iso()))
        conn().commit()
        return _row(conn().execute("SELECT * FROM messages WHERE id = ?", (cur.lastrowid,)).fetchone())


def messages(limit: int = 100) -> list[dict]:
    with _lock:
        rows = conn().execute("SELECT * FROM messages ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    return [_row(r) for r in reversed(rows)]
