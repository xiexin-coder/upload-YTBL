"""press 状态库（SQLite）：作业状态机 + 发布记录，防重复发布、可复盘。"""
from __future__ import annotations

import datetime
import json
import sqlite3
from typing import Any

from .config import DB_PATH

SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs (
    slug TEXT PRIMARY KEY,
    product TEXT NOT NULL,
    docs_url TEXT NOT NULL DEFAULT '',
    stage TEXT NOT NULL DEFAULT 'draft',
    extra_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS publishes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    slug TEXT NOT NULL,
    language TEXT NOT NULL,
    platform TEXT NOT NULL,
    video_id TEXT NOT NULL DEFAULT '',
    url TEXT NOT NULL DEFAULT '',
    title TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'published',
    payload_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL,
    UNIQUE (slug, language, platform)
);
"""

STAGES = ["draft", "researched", "scripted", "rendered", "meta_ready", "approved", "published", "tracked"]


def _now() -> str:
    return datetime.datetime.now().isoformat(timespec="seconds")


def connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with connect() as conn:
        conn.executescript(SCHEMA)


def upsert_job(slug: str, product: str, docs_url: str = "", stage: str = "draft", extra: dict | None = None) -> None:
    init_db()
    now = _now()
    with connect() as conn:
        row = conn.execute("SELECT slug FROM jobs WHERE slug=?", (slug,)).fetchone()
        if row:
            conn.execute("UPDATE jobs SET product=?, docs_url=?, updated_at=? WHERE slug=?", (product, docs_url, now, slug))
        else:
            conn.execute(
                "INSERT INTO jobs (slug, product, docs_url, stage, extra_json, created_at, updated_at) VALUES (?,?,?,?,?,?,?)",
                (slug, product, docs_url, stage, json.dumps(extra or {}, ensure_ascii=False), now, now),
            )


def set_stage(slug: str, stage: str) -> None:
    init_db()
    with connect() as conn:
        conn.execute("UPDATE jobs SET stage=?, updated_at=? WHERE slug=?", (stage, _now(), slug))


def get_job(slug: str) -> dict[str, Any] | None:
    init_db()
    with connect() as conn:
        row = conn.execute("SELECT * FROM jobs WHERE slug=?", (slug,)).fetchone()
    if not row:
        return None
    d = dict(row)
    try:
        d["extra"] = json.loads(d.get("extra_json") or "{}")
    except Exception:
        d["extra"] = {}
    return d


def list_jobs() -> list[dict[str, Any]]:
    init_db()
    with connect() as conn:
        rows = conn.execute("SELECT * FROM jobs ORDER BY updated_at DESC").fetchall()
    return [dict(r) for r in rows]


def record_publish(slug: str, language: str, platform: str, video_id: str, url: str, title: str, payload: dict) -> None:
    init_db()
    with connect() as conn:
        conn.execute(
            """INSERT INTO publishes (slug, language, platform, video_id, url, title, payload_json, created_at)
               VALUES (?,?,?,?,?,?,?,?)
               ON CONFLICT(slug, language, platform) DO UPDATE SET
                 video_id=excluded.video_id, url=excluded.url, title=excluded.title,
                 payload_json=excluded.payload_json, created_at=excluded.created_at""",
            (slug, language, platform, video_id, url, title, json.dumps(payload, ensure_ascii=False, default=str), _now()),
        )


def get_publishes(slug: str | None = None) -> list[dict[str, Any]]:
    init_db()
    with connect() as conn:
        if slug:
            rows = conn.execute("SELECT * FROM publishes WHERE slug=? ORDER BY id", (slug,)).fetchall()
        else:
            rows = conn.execute("SELECT * FROM publishes ORDER BY id").fetchall()
    return [dict(r) for r in rows]
