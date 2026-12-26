#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""studio 配置：分辨率、转场、字幕、Whisper、B 站投稿。"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


STUDIO_ROOT = Path(__file__).resolve().parents[1]
APP_ROOT = STUDIO_ROOT.parent
DEFAULT_CONFIG_PATH = STUDIO_ROOT / "config.json"
APP_CONFIG_PATH = APP_ROOT / "config" / "config.json"


def _read_json(path: Path) -> dict[str, Any]:
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        return {}
    except Exception as exc:
        raise SystemExit(f"读取配置文件失败：{path} -> {exc}")


@dataclass
class VideoSettings:
    width: int = 1920
    height: int = 1080
    fps: int = 30
    transition: str = "fade"                # fade（快，黑场过渡）/ crossfade（叠化，慢）/ none
    transition_seconds: float = 0.4
    clip_audio_volume: float = 0.15         # 有旁白时，游戏原声压低
    no_voice_audio_volume: float = 1.0      # 没旁白时，保留素材原声
    preset: str = "veryfast"
    threads: int = 4


@dataclass
class SubtitleSettings:
    enabled: bool = True
    font_name: str = "Microsoft YaHei"
    font_file: str = r"C:\Windows\Fonts\msyh.ttc"
    font_size: int = 15
    primary_color: str = "&H00FFFFFF"
    outline_color: str = "&H00000000"
    outline: float = 1.6
    shadow: float = 0.6
    margin_v: int = 48
    max_chars_per_line: int = 22


@dataclass
class WhisperSettings:
    model: str = "small"
    device: str = "cpu"
    compute_type: str = "int8"
    language: str = "zh"
    beam_size: int = 5
    vad: bool = True
    hf_endpoint: str = "https://hf-mirror.com"
    download_root: str = "models"
    initial_prompt: str = (
        "原神，至冬女皇，阿纳斯塔西娅，达妮卡，提瓦特，极夜，七神，尘世七执政，愚人众，"
        "圣遗物，深渊，命座，元素战技，元素爆发，抽卡，原石，纠缠之缘，保底，卡池，配队，版本更新。"
    )
    glossary: dict[str, str] = field(default_factory=dict)  # 人工纠错：{"识别错": "正确"}


@dataclass
class AudioSettings:
    voiceover_volume: float = 1.0
    bgm_volume: float = 0.12
    bgm_fade_out: float = 2.0


@dataclass
class BilibiliSettings:
    cookie_file: str = "cookies/bili_cookies.json"
    tid: int = 172                       # 游戏区 > 手机游戏
    topic_name: str = "原神UP主激励计划"
    topic_id: int | None = 3219
    mission_id: int | None = None        # 留空则按话题自动解析
    original: bool = True
    no_reprint: bool = True
    submit_api: str = "auto"
    open_elec: bool = False
    up_close_reply: bool = False


@dataclass
class YouTubeSettings:
    client_secret_file: str = "credentials/client_secret.json"
    token_file: str = "credentials/token.json"
    category_id: str = "20"              # 20 = Gaming
    privacy_status: str = "public"      # private / unlisted / public
    language: str = "en"
    made_for_kids: bool = False
    self_declared_made_for_kids: bool = False
    playlist_id: str = ""
    proxy: str = ""                     # 如 http://127.0.0.1:11304；直连留空


@dataclass
class StudioSettings:
    video: VideoSettings = field(default_factory=VideoSettings)
    subtitles: SubtitleSettings = field(default_factory=SubtitleSettings)
    whisper: WhisperSettings = field(default_factory=WhisperSettings)
    audio: AudioSettings = field(default_factory=AudioSettings)
    bilibili: BilibiliSettings = field(default_factory=BilibiliSettings)
    youtube: YouTubeSettings = field(default_factory=YouTubeSettings)
    commentary_max_source_seconds: int = 30
    commentary_max_source_fraction: float = 0.25
    ffmpeg_path: str = ""
    ffprobe_path: str = ""

    @property
    def models_dir(self) -> Path:
        base = Path(self.whisper.download_root)
        return base if base.is_absolute() else (STUDIO_ROOT / base)

    def resolve_ffmpeg(self) -> str:
        if self.ffmpeg_path:
            path = Path(self.ffmpeg_path)
            if not path.is_absolute():
                path = STUDIO_ROOT / path
            if path.exists():
                return str(path)
        bundled = APP_ROOT / "ffmpeg" / "ffmpeg.exe"
        return str(bundled) if bundled.exists() else "ffmpeg"

    def resolve_ffprobe(self) -> str:
        if self.ffprobe_path:
            path = Path(self.ffprobe_path)
            if not path.is_absolute():
                path = STUDIO_ROOT / path
            if path.exists():
                return str(path)
        bundled = APP_ROOT / "ffmpeg" / "ffprobe.exe"
        return str(bundled) if bundled.exists() else "ffprobe"


def load_settings(path: Path | str | None = None) -> StudioSettings:
    raw = _read_json(Path(path) if path else DEFAULT_CONFIG_PATH)
    settings = StudioSettings()

    for section, target in (
        ("video", settings.video),
        ("subtitles", settings.subtitles),
        ("whisper", settings.whisper),
        ("audio", settings.audio),
        ("bilibili", settings.bilibili),
        ("youtube", settings.youtube),
    ):
        for key, value in (raw.get(section) or {}).items():
            if hasattr(target, key):
                setattr(target, key, value)

    settings.ffmpeg_path = raw.get("ffmpeg_path", settings.ffmpeg_path)
    settings.ffprobe_path = raw.get("ffprobe_path", settings.ffprobe_path)
    settings.commentary_max_source_seconds = int(raw.get("commentary_max_source_seconds", settings.commentary_max_source_seconds))
    settings.commentary_max_source_fraction = float(raw.get("commentary_max_source_fraction", settings.commentary_max_source_fraction))

    # 复用主程序里的 Cookie 路径（若 studio 没显式改过）
    app_cfg = _read_json(APP_CONFIG_PATH)
    if app_cfg.get("BILIBILI_COOKIES_PATH") and settings.bilibili.cookie_file == "cookies/bili_cookies.json":
        settings.bilibili.cookie_file = app_cfg["BILIBILI_COOKIES_PATH"]
    return settings
