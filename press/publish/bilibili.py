"""B 站发布适配器：复用 press/vendor/modules 下的 bili_sdk（原创投稿，支持 dry-run）。"""
from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path
from typing import Any

from ..config import BILI_COOKIE, DEFAULTS, INTERNAL_DIR
from ..jobs import Job


def _load_sdk():
    if str(INTERNAL_DIR) not in sys.path:
        sys.path.insert(0, str(INTERNAL_DIR))
    try:
        from modules.bilibili_auth import load_credential_from_file, validate_credential_remote
        from modules.bilibili_runtime import configure_bilibili_runtime
        from modules.bili_sdk import video_uploader
    except ImportError as exc:
        raise SystemExit(
            f"加载 B 站 SDK 失败：{exc}\n请先安装依赖：python -m pip install pycryptodomex qrcode"
        ) from exc
    configure_bilibili_runtime()
    return video_uploader, load_credential_from_file, validate_credential_remote


def check_login() -> tuple[bool, str]:
    """校验 B 站 Cookie 是否仍有效（不依赖 SDK，纯 HTTP）。"""
    import json as _json
    import urllib.request

    if not BILI_COOKIE.exists():
        return False, f"缺少 Cookie 文件：{BILI_COOKIE}"
    try:
        ck = _json.loads(BILI_COOKIE.read_text(encoding="utf-8-sig"))
        header = "; ".join(f"{c['name']}={c['value']}" for c in ck if "bilibili" in str(c.get("domain", "")))
        req = urllib.request.Request(
            "https://api.bilibili.com/x/web-interface/nav",
            headers={"User-Agent": "Mozilla/5.0", "Cookie": header, "Referer": "https://www.bilibili.com/"},
        )
        data = _json.loads(urllib.request.urlopen(req, timeout=20).read())
        d = data.get("data") or {}
        if data.get("code") == 0 and d.get("isLogin"):
            return True, f"已登录：{d.get('uname')} (mid={d.get('mid')})"
        return False, f"Cookie 未登录：{data.get('message')}"
    except Exception as exc:  # noqa: BLE001
        return False, f"校验失败：{type(exc).__name__}: {exc}"


def publish(job: Job, lang: str, meta: dict[str, Any], *, dry_run: bool = True, tid: int | None = None) -> dict[str, Any]:
    video = job.video(lang)
    cover = job.cover(lang)
    if not video.exists():
        raise SystemExit(f"成片不存在：{video}")
    if not cover.exists():
        raise SystemExit(f"封面不存在：{cover}（可运行 python -m press cover {job.slug}）")

    cfg = job.platform_config("bilibili")
    tid = tid or int(cfg.get("tid") or DEFAULTS["bilibili"]["tid"])
    title = str(meta.get("title") or "")[:80]
    desc = str(meta.get("description") or "")[:2000]
    tags = [str(t) for t in (meta.get("tags") or []) if str(t).strip()][:10]

    payload: dict[str, Any] = {
        "platform": "bilibili",
        "language": lang,
        "title": title,
        "desc": desc,
        "tags": tags,
        "tid": tid,
        "copyright": 1,          # 1 = 自制（原创）
        "no_reprint": True,
        "pinned_comment_draft": meta.get("pinned_comment", ""),
        "dynamic_draft": meta.get("dynamic", ""),
        "video": str(video),
        "cover": str(cover),
    }

    if dry_run:
        payload["dry_run"] = True
        return payload

    video_uploader, load_credential, validate_remote = _load_sdk()
    credential = load_credential(str(BILI_COOKIE))
    ok, message = validate_remote(credential)
    if not ok:
        raise SystemExit(f"B 站登录态无效：{message}")

    vmeta = video_uploader.VideoMeta(
        tid=tid,
        title=title,
        desc=desc,
        cover=str(cover),
        tags=tags,
        original=True,
        no_reprint=True,
        up_close_reply=False,
        open_elec=False,
    )
    page = video_uploader.VideoUploaderPage(path=str(video), title=title)
    uploader = video_uploader.VideoUploader(
        pages=[page],
        meta=vmeta,
        credential=credential,
        cover=str(cover),
        submit_api=str(cfg.get("submit_api") or "auto"),
    )

    last = {"v": -1}

    @uploader.on(video_uploader.VideoUploaderEvents.AFTER_CHUNK.value)
    def on_chunk(data):
        pct = data.get("percent") if isinstance(data, dict) else None
        if isinstance(pct, (int, float)) and int(pct) >= last["v"] + 10:
            last["v"] = int(pct)
            print(f"[bilibili] 上传进度 {int(pct)}%")

    @uploader.on(video_uploader.VideoUploaderEvents.SUBMIT_FAILED.value)
    def on_failed(data):
        print(f"[bilibili] 投稿失败：{data}")

    print(f"[bilibili] 开始投稿：{video.name} -> {title}")
    result = asyncio.run(uploader.start())
    payload["result"] = str(result)
    payload["dry_run"] = False
    return payload


def result_to_record(job: Job, lang: str, payload: dict[str, Any]) -> tuple[str, str]:
    """从 SDK 返回里尽量提取 BV 号与链接。"""
    raw = str(payload.get("result") or "")
    import re

    m = re.search(r"(BV[0-9A-Za-z]{10})", raw)
    bvid = m.group(1) if m else ""
    url = f"https://www.bilibili.com/video/{bvid}" if bvid else ""
    return bvid, url
