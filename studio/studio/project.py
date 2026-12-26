#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""studio 项目：目录结构、素材发现、脚本与发布元数据。"""

from __future__ import annotations

import copy
import json
import re
import shutil
from datetime import datetime
from pathlib import Path
from typing import Any

from .config import STUDIO_ROOT, StudioSettings

VIDEO_EXTS = {".mp4", ".mov", ".mkv", ".avi", ".m4v", ".webm", ".flv"}
AUDIO_EXTS = {".wav", ".mp3", ".m4a", ".aac", ".flac", ".ogg"}

PROJECT_DIRS = ("clips", "voice", "bgm", "cover", "output", "temp")


def slugify(text: str) -> str:
    cleaned = re.sub(r"[^0-9A-Za-z\u4e00-\u9fff]+", "_", text.strip())
    cleaned = cleaned.strip("_")
    return cleaned[:40] or "genshin_project"


def _fmt_duration(seconds: Any) -> str:
    try:
        total = int(seconds)
    except (TypeError, ValueError):
        total = 0
    return f"{total // 60}:{total % 60:02d}"


def render_shotlist(script: dict[str, Any]) -> str:
    lines = ["# 素材拍摄清单", ""]
    lines.append("把录好的素材按顺序命名后放进本目录，例如 `01_雪原空镜.mp4`、`02_角色待机.mp4`。")
    lines.append("脚本里的 S 编号只用于对照，不必写进文件名。")
    lines.append("")
    lines.append("| 编号 | 画面 | 目标时长 | 优先级 | 录制提示 |")
    lines.append("|---|---|---:|---|---|")
    for shot in script.get("shot_list") or []:
        lines.append(
            f"| {shot.get('id', '')} | {shot.get('desc', '')} | {shot.get('seconds', '')}s | "
            f"{shot.get('priority', '')} | {shot.get('tip', '')} |"
        )
    lines.append("")
    lines.append("## 分段对照")
    lines.append("")
    for section in script.get("sections") or []:
        lines.append(
            f"- {_fmt_duration(section.get('start'))}-{_fmt_duration(section.get('end'))} "
            f"**{section.get('name', '')}**：{section.get('visual', '')}"
        )
    return "\n".join(lines)


class Project:
    def __init__(self, root: Path, settings: StudioSettings):
        self.root = root
        self.settings = copy.deepcopy(settings)
        self.meta: dict[str, Any] = {}
        self.script: dict[str, Any] = {}

    # ---------- 加载 / 保存 ----------
    @classmethod
    def load(cls, root: Path | str, settings: StudioSettings) -> "Project":
        root = Path(root).resolve()
        if not (root / "project.json").exists():
            raise SystemExit(f"不是 studio 项目目录（缺少 project.json）：{root}")
        project = cls(root, settings)
        project.meta = json.loads((root / "project.json").read_text(encoding="utf-8-sig"))
        script_name = project.meta.get("script", "script.json")
        script_path = root / script_name
        if script_path.exists():
            project.script = json.loads(script_path.read_text(encoding="utf-8-sig"))
        project._apply_overrides()
        return project

    def _apply_overrides(self) -> None:
        for section, target in (
            ("video", self.settings.video),
            ("subtitles", self.settings.subtitles),
            ("audio", self.settings.audio),
            ("bilibili", self.settings.bilibili),
            ("youtube", self.settings.youtube),
        ):
            for key, value in (self.meta.get(section) or {}).items():
                if hasattr(target, key):
                    setattr(target, key, value)

    def save(self) -> None:
        (self.root / "project.json").write_text(
            json.dumps(self.meta, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    # ---------- 素材 ----------
    @property
    def clips_dir(self) -> Path:
        return self.root / "clips"

    def clip_paths(self) -> list[Path]:
        explicit = self.meta.get("clips")
        if explicit:
            paths = [self.root / item for item in explicit]
            return [path for path in paths if path.exists()]
        if not self.clips_dir.exists():
            return []
        return sorted(
            path for path in self.clips_dir.iterdir()
            if path.is_file() and path.suffix.lower() in VIDEO_EXTS and not path.name.startswith(".")
        )

    def _first_in(self, folder: str, exts: set[str], explicit: str | None) -> Path | None:
        if explicit:
            path = self.root / explicit
            return path if path.exists() else None
        directory = self.root / folder
        if not directory.exists():
            return None
        for path in sorted(directory.iterdir()):
            if path.is_file() and path.suffix.lower() in exts:
                return path
        return None

    def voiceover_path(self) -> Path | None:
        return self._first_in("voice", AUDIO_EXTS | VIDEO_EXTS, self.meta.get("voiceover"))

    def bgm_path(self) -> Path | None:
        return self._first_in("bgm", AUDIO_EXTS, self.meta.get("bgm"))

    def cover_path(self) -> Path | None:
        explicit = self.meta.get("cover_image")
        if explicit and (self.root / explicit).exists():
            return self.root / explicit
        candidate = self.root / "cover" / "cover.jpg"
        return candidate if candidate.exists() else None

    # ---------- 输出 ----------
    @property
    def rough_path(self) -> Path:
        return self.root / "temp" / "rough.mp4"

    @property
    def srt_path(self) -> Path:
        return self.root / "temp" / "subtitles.srt"

    @property
    def final_path(self) -> Path:
        return self.root / "output" / "final.mp4"

    @property
    def publish_result_path(self) -> Path:
        return self.root / "output" / "publish_result.json"

    # ---------- 发布元数据 ----------
    def target(self) -> str:
        return str(self.meta.get("target") or self.script.get("target_platform") or "bilibili")

    def subtitle_language(self) -> str:
        return str(self.meta.get("subtitle_language") or ("en" if self.target() == "youtube" else "zh"))

    def title(self) -> str:
        title = self.meta.get("title") or (self.script.get("title_options") or ["原神原创视频"])[0]
        return str(title)[:100 if self.target() == "youtube" else 80]

    def description(self) -> str:
        desc = self.meta.get("description") or self.script.get("description") or ""
        return str(desc)[:5000 if self.target() == "youtube" else 2000]

    def tags(self) -> list[str]:
        tags = self.meta.get("tags") or self.script.get("tags") or ["原神"]
        tags = [str(tag).strip()[:30] for tag in tags if str(tag).strip()][:15]
        if self.target() == "youtube":
            return tags[:15]
        tags = [tag[:20] for tag in tags][:10]
        if "原神UP主激励计划" not in tags:
            tags = (tags + ["原神UP主激励计划"])[:10]
        return tags

    def cover_text(self) -> tuple[str, str]:
        cover = self.meta.get("cover") or self.script.get("cover") or {}
        return str(cover.get("main", "")), str(cover.get("sub", ""))


def create_project(
    script_path: Path | str,
    name: str | None,
    settings: StudioSettings,
    projects_dir: Path | None = None,
    target: str = "bilibili",
) -> Project:
    script_path = Path(script_path).resolve()
    if not script_path.exists():
        raise SystemExit(f"脚本不存在：{script_path}")
    script = json.loads(script_path.read_text(encoding="utf-8-sig"))

    base = projects_dir or (STUDIO_ROOT / "projects")
    folder = slugify(name or script.get("topic") or "genshin_project")
    root = base / folder
    if root.exists() and any(root.iterdir()):
        root = base / f"{folder}_{datetime.now():%H%M%S}"
    for sub in PROJECT_DIRS:
        (root / sub).mkdir(parents=True, exist_ok=True)

    shutil.copyfile(script_path, root / "script.json")
    (root / "clips" / "SHOTLIST.md").write_text(render_shotlist(script), encoding="utf-8")
    (root / "clips" / "README.txt").write_text(
        "把录好的原神素材放进这个目录。\n"
        "建议按播放顺序命名：01_xxx.mp4、02_xxx.mp4……\n"
        "支持 mp4/mov/mkv/avi；素材里的原声会被保留（有旁白时自动压低）。\n",
        encoding="utf-8",
    )

    title = (script.get("title_options") or ["原神原创视频"])[0]
    meta = {
        "name": root.name,
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "target": target,
        "script": "script.json",
        "title": title,
        "description": script.get("description", ""),
        "tags": script.get("tags", []),
        "cover": script.get("cover", {}),
        "voiceover": "",
        "bgm": "",
        "video": {},
        "subtitles": {},
        "audio": {},
        "bilibili": {
            "tid": settings.bilibili.tid,
            "topic_name": settings.bilibili.topic_name,
            "topic_id": settings.bilibili.topic_id,
            "mission_id": settings.bilibili.mission_id,
            "original": settings.bilibili.original,
            "no_reprint": settings.bilibili.no_reprint,
        },
        "youtube": {
            "category_id": settings.youtube.category_id,
            "privacy_status": settings.youtube.privacy_status,
            "language": settings.youtube.language,
        },
    }
    (root / "project.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    return Project.load(root, settings)
