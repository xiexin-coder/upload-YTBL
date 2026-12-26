"""press 配置：路径、LLM（复用主程序 config.json 的 DeepSeek 密钥）、平台限制与时间轴。"""
from __future__ import annotations

import json
import os
import shutil
from pathlib import Path

PRESS_ROOT = Path(__file__).resolve().parent
APP_ROOT = PRESS_ROOT.parent
PROJECTS_DIR = PRESS_ROOT / "projects"
DB_PATH = PRESS_ROOT / "press.db"


def _tool(name: str) -> Path:
    """优先使用项目内 ffmpeg/，不存在则回退到系统 PATH 上的工具。"""
    local = APP_ROOT / "ffmpeg" / name
    return local if local.exists() else Path(shutil.which(name) or name)


APP_CONFIG = APP_ROOT / "config" / "config.json"
FFMPEG = _tool("ffmpeg.exe")
FFPROBE = _tool("ffprobe.exe")
BILI_COOKIE = APP_ROOT / "cookies" / "bili_cookies.json"
STUDIO_ROOT = APP_ROOT / "studio"
YT_CLIENT_SECRET = STUDIO_ROOT / "credentials" / "client_secret.json"
YT_TOKEN = STUDIO_ROOT / "credentials" / "token.json"
YT_PROXY = os.environ.get("PRESS_YT_PROXY", "http://127.0.0.1:11304")
# B 站 SDK 已从 _internal 迁入 press/vendor（sys.path 指向此目录，下含 modules 包）
BILI_VENDOR = PRESS_ROOT / "vendor"
INTERNAL_DIR = BILI_VENDOR

# 平台硬限制
LIMITS = {
    "bilibili": {"title": 80, "description": 2000, "tags": 10, "tag_len": 20},
    "youtube": {"title": 100, "description": 5000, "tags_total": 480, "tags": 15},
}

# 60 秒教程片的固定时间轴（与模板一致），用于简介章节与校验
TIMELINE = [
    ("0:00", "结果展示"),
    ("0:10", "3 步操作"),
    ("0:38", "避坑提醒"),
    ("0:48", "下一步扩展"),
    ("0:54", "收尾"),
]

# 平台默认参数
DEFAULTS = {
    "bilibili": {"tid": 231},        # 科技 -> 计算机技术；软件类可改 230
    "youtube": {"category_id": "28"},  # Science & Technology
}


def load_llm() -> dict:
    """从主程序 config/config.json 读取 LLM 配置（DeepSeek / OpenAI 兼容）。"""
    key = os.environ.get("PRESS_LLM_API_KEY", "")
    base = os.environ.get("PRESS_LLM_BASE_URL", "")
    model = os.environ.get("PRESS_LLM_MODEL", "")
    if not (key and base and model):
        cfg = {}
        if APP_CONFIG.exists():
            cfg = json.loads(APP_CONFIG.read_text(encoding="utf-8-sig"))
        key = key or cfg.get("OPENAI_API_KEY", "")
        base = base or cfg.get("OPENAI_BASE_URL", "https://api.deepseek.com/v1")
        model = model or cfg.get("OPENAI_MODEL_NAME", "deepseek-chat")
    if not key:
        raise SystemExit("未配置 LLM 密钥：请设置 PRESS_LLM_API_KEY 或在 config/config.json 填 OPENAI_API_KEY")
    return {"api_key": key, "base_url": base.rstrip("/"), "model": model, "timeout": int(cfg.get("OPENAI_TIMEOUT_SECONDS", 600)) if "cfg" in locals() else 600}


def ensure_dirs() -> None:
    PROJECTS_DIR.mkdir(parents=True, exist_ok=True)
