"""YouTube 发布适配器：YouTube Data API v3（OAuth2 + resumable upload + 缩略图）。

OAuth 凭证复用 studio/credentials：client_secret.json（Desktop app）+ token.json。
Scope 需要 youtube.upload / youtube.force-ssl；授权方式：
    双击 studio\\auth_youtube.bat（或 cd studio && python auth_youtube.py）
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from ..config import DEFAULTS, YT_CLIENT_SECRET, YT_PROXY, YT_TOKEN
from ..jobs import Job

SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.force-ssl",
]


def _lang_code(lang: str) -> str:
    return "zh-Hans" if lang == "zh" else "en"


def check_auth(online: bool = True) -> tuple[bool, str]:
    try:
        import google.auth  # noqa: F401
        import googleapiclient  # noqa: F401
    except Exception:
        return False, "缺依赖：python -m pip install google-auth google-auth-oauthlib google-auth-httplib2 google-api-python-client"
    if not YT_TOKEN.exists():
        return False, f"缺少 token：{YT_TOKEN}（先双击 studio\\auth_youtube.bat 重新授权）"
    if not YT_CLIENT_SECRET.exists():
        return False, f"缺少 client_secret：{YT_CLIENT_SECRET}"
    if not online:
        return True, "token 与依赖存在（未联网校验）"
    try:
        import urllib.parse
        import urllib.request
        import urllib.error

        t = json.loads(YT_TOKEN.read_text(encoding="utf-8-sig"))
        if not t.get("refresh_token"):
            return False, "token 无 refresh_token，需重新授权"
        data = urllib.parse.urlencode({
            "client_id": t["client_id"], "client_secret": t["client_secret"],
            "refresh_token": t["refresh_token"], "grant_type": "refresh_token",
        }).encode()
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({"https": YT_PROXY, "http": YT_PROXY}))
        req = urllib.request.Request("https://oauth2.googleapis.com/token", data=data)
        opener.open(req, timeout=25).read()
        return True, "token 可刷新（授权有效）"
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", "replace")
        if "invalid_grant" in body:
            return False, "refresh token 已过期或被撤销（invalid_grant），需双击 studio\\auth_youtube.bat 重新授权（个人 Gmail 项目可先把 OAuth 应用发布到 Production，避免 7 天过期）"
        return False, f"校验失败 HTTP {exc.code}: {body[:120]}"
    except Exception as exc:  # noqa: BLE001
        return False, f"校验失败：{type(exc).__name__}: {exc}"


def _build_youtube(credentials):
    import httplib2
    from google_auth_httplib2 import AuthorizedHttp
    from googleapiclient.discovery import build

    http = httplib2.Http(proxy_info=httplib2.proxy_info_from_url(YT_PROXY), timeout=120) if YT_PROXY else httplib2.Http(timeout=120)
    http.redirect_codes = tuple(code for code in http.redirect_codes if code != 308)
    return build("youtube", "v3", http=AuthorizedHttp(credentials, http=http), cache_discovery=False)


def publish(job: Job, lang: str, meta: dict[str, Any], *, dry_run: bool = True,
            privacy: str | None = None, category_id: str | None = None) -> dict[str, Any]:
    video = job.video(lang)
    cover = job.cover(lang)
    if not video.exists():
        raise SystemExit(f"成片不存在：{video}")
    if not cover.exists():
        raise SystemExit(f"封面不存在：{cover}（可运行 python -m press cover {job.slug}）")

    cfg = job.platform_config("youtube")
    privacy = privacy or str(cfg.get("privacy_status") or "public")
    category = str(category_id or cfg.get("category_id") or DEFAULTS["youtube"]["category_id"])
    title = str(meta.get("title") or "")[:100]
    desc = str(meta.get("description") or "")[:5000]
    tags = [str(t) for t in (meta.get("tags") or []) if str(t).strip()][:15]

    body = {
        "snippet": {
            "title": title,
            "description": desc,
            "tags": tags,
            "categoryId": category,
            "defaultLanguage": _lang_code(lang),
        },
        "status": {
            "privacyStatus": privacy,
            "selfDeclaredMadeForKids": False,
        },
    }
    payload: dict[str, Any] = {
        "platform": "youtube",
        "language": lang,
        "dry_run": dry_run,
        "payload": body,
        "pinned_comment_draft": meta.get("pinned_comment", ""),
        "video": str(video),
        "thumbnail": str(cover),
    }
    if dry_run:
        return payload

    ok, msg = check_auth(online=False)
    if not ok:
        raise SystemExit(f"YouTube 未就绪：{msg}")
    from google.oauth2.credentials import Credentials
    from googleapiclient.http import MediaFileUpload

    credentials = Credentials.from_authorized_user_file(str(YT_TOKEN), SCOPES)
    youtube = _build_youtube(credentials)

    media = MediaFileUpload(str(video), chunksize=8 * 1024 * 1024, resumable=True, mimetype="video/mp4")
    request = youtube.videos().insert(part="snippet,status", body=body, media_body=media, notifySubscribers=True)
    print(f"[youtube] 开始上传：{video.name} -> {title}")
    response = None
    while response is None:
        status, response = request.next_chunk()
        if status:
            print(f"[youtube] 上传进度 {int(status.progress() * 100)}%")

    video_id = response.get("id", "")
    payload["video_id"] = video_id
    payload["url"] = f"https://youtu.be/{video_id}"
    payload["dry_run"] = False

    try:
        youtube.thumbnails().set(
            videoId=video_id, media_body=MediaFileUpload(str(cover), mimetype="image/jpeg")
        ).execute()
        payload["thumbnail_set"] = True
    except Exception as exc:  # noqa: BLE001
        payload["thumbnail_set"] = False
        payload["thumbnail_error"] = str(exc)[:200]
        print(f"[youtube] 缩略图设置失败（视频已上传）：{exc}")

    return payload
