"""press 作业（产品教程项目）目录与数据访问。"""
from __future__ import annotations

import json
import re
import datetime
from pathlib import Path
from typing import Any

from .config import PROJECTS_DIR, DEFAULTS, FFMPEG


def slugify(text: str) -> str:
    s = re.sub(r"[^0-9A-Za-z\u4e00-\u9fff]+", "-", text.strip().lower()).strip("-")
    return s[:48] or "job"


class Job:
    def __init__(self, root: Path):
        self.dir = root
        self.slug = root.name
        self.meta: dict[str, Any] = {}
        jf = root / "job.json"
        if jf.exists():
            self.meta = json.loads(jf.read_text(encoding="utf-8-sig"))

    # ---- 数据 ----
    @property
    def product(self) -> str:
        return str(self.meta.get("product") or self.slug)

    @property
    def docs_url(self) -> str:
        return str(self.meta.get("docs_url") or "")

    @property
    def languages(self) -> list[str]:
        return list(self.meta.get("languages") or ["zh", "en"])

    def copy(self) -> dict[str, dict[str, str]]:
        p = self.dir / "copy.json"
        return json.loads(p.read_text(encoding="utf-8-sig")) if p.exists() else {}

    def narration(self) -> dict[str, Any]:
        p = self.dir / "narration.json"
        return json.loads(p.read_text(encoding="utf-8-sig")) if p.exists() else {}

    def factcheck(self) -> str:
        for name in ("factcheck.md", "script.md"):
            p = self.dir / name
            if p.exists():
                return p.read_text(encoding="utf-8-sig")
        return ""

    def video(self, lang: str) -> Path:
        out = self.dir / "output"
        for name in (f"{lang}.mp4", f"tutorial-{lang}.mp4"):
            p = out / name
            if p.exists():
                return p
        return out / f"{lang}.mp4"

    def cover(self, lang: str) -> Path:
        out = self.dir / "output"
        for name in (f"cover-{lang}.jpg", f"cover-{lang}.png"):
            p = out / name
            if p.exists():
                return p
        return out / f"cover-{lang}.jpg"

    def meta_file(self, lang: str) -> Path:
        return self.dir / f"meta.{lang}.json"

    def load_meta(self, lang: str) -> dict[str, Any] | None:
        p = self.meta_file(lang)
        if not p.exists():
            return None
        return json.loads(p.read_text(encoding="utf-8-sig"))

    def platform_config(self, platform: str) -> dict[str, Any]:
        cfg = dict(DEFAULTS.get(platform, {}))
        cfg.update(((self.meta.get("targets") or {}).get(platform) or {}))
        return cfg

    def save_meta(self) -> None:
        (self.dir / "job.json").write_text(json.dumps(self.meta, ensure_ascii=False, indent=2), encoding="utf-8")


def create_job(product: str, docs_url: str = "", slug: str | None = None, languages: list[str] | None = None,
               targets: dict | None = None) -> Job:
    slug = slug or slugify(product)
    root = PROJECTS_DIR / slug
    for sub in ("output", "research", "audio", "render"):
        (root / sub).mkdir(parents=True, exist_ok=True)
    meta = {
        "slug": slug,
        "product": product,
        "docs_url": docs_url,
        "template": "tutorial-cli",
        "languages": languages or ["zh", "en"],
        "targets": targets or {"bilibili": dict(DEFAULTS["bilibili"]), "youtube": dict(DEFAULTS["youtube"])},
        "created_at": datetime.datetime.now().isoformat(timespec="seconds"),
    }
    (root / "job.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    return Job(root)


def load_job(slug: str | None = None) -> Job:
    if not slug:
        raise SystemExit("请指定作业 slug（例如 --job google-cloud）；可用 python -m press status 查看")
    root = PROJECTS_DIR / slug
    if not (root / "job.json").exists():
        raise SystemExit(f"找不到作业：{slug}（{root}）")
    return Job(root)


def list_job_dirs() -> list[Job]:
    if not PROJECTS_DIR.exists():
        return []
    return [Job(p) for p in sorted(PROJECTS_DIR.iterdir()) if (p / "job.json").exists()]


def make_cover(video: Path, cover: Path, at: float = 5.0) -> bool:
    """从成片抽一帧作为默认封面（B站/YouTube 缩略图）。"""
    import subprocess

    cover.parent.mkdir(parents=True, exist_ok=True)
    exe = str(FFMPEG) if FFMPEG.exists() else "ffmpeg"
    try:
        subprocess.run(
            [exe, "-v", "error", "-y", "-ss", f"{at}", "-i", str(video), "-frames:v", "1", "-q:v", "2", str(cover)],
            check=True, timeout=120,
        )
        return cover.exists() and cover.stat().st_size > 0
    except Exception:
        return False
