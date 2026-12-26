#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""YouTube 原创投稿：OAuth2 + resumable upload + 缩略图。"""

from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from typing import Any

from .config import STUDIO_ROOT, StudioSettings
from .project import Project

log = logging.getLogger("studio.youtube")

SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.force-ssl",
]


def _resolve(settings: StudioSettings, value: str) -> Path:
    path = Path(value)
    return path if path.is_absolute() else (STUDIO_ROOT / path)


def client_secret_path(settings: StudioSettings) -> Path:
    return _resolve(settings, settings.youtube.client_secret_file)


def token_path(settings: StudioSettings) -> Path:
    return _resolve(settings, settings.youtube.token_file)


def get_credentials(settings: StudioSettings, interactive: bool = False, open_browser: bool = True, timeout_seconds: int | None = None):
    try:
        from google.oauth2.credentials import Credentials
        from google_auth_oauthlib.flow import InstalledAppFlow
    except ImportError as exc:
        raise SystemExit(
            "缺少 Google API 依赖：python -m pip install google-auth google-auth-oauthlib google-api-python-client"
        ) from exc

    token_file = token_path(settings)
    credentials = None
    if token_file.exists():
        credentials = Credentials.from_authorized_user_file(str(token_file), SCOPES)

    # 非交互模式下，过期但仍有 refresh_token 的凭据直接返回，让 AuthorizedHttp 走代理刷新
    if not interactive and credentials and (credentials.valid or credentials.refresh_token):
        return credentials
    if not interactive:
        raise SystemExit(
            f"YouTube 未授权或 token 失效：先运行 python auth_youtube.py（token 应保存到 {token_file}）"
        )

    secret = client_secret_path(settings)
    if not secret.exists():
        raise SystemExit(
            f"缺少 OAuth 客户端文件：{secret}\n"
            "请到 Google Cloud Console -> APIs & Services -> Credentials 创建 OAuth Client ID（Desktop app），"
            "下载 JSON 放到该路径。"
        )
    import json

    client_config = json.loads(secret.read_text(encoding="utf-8-sig"))
    is_web_client = "web" in client_config and "installed" not in client_config
    flow = InstalledAppFlow.from_client_config(client_config, SCOPES)
    port = 8080 if is_web_client else 0
    try:
        credentials = flow.run_local_server(
            port=port,
            prompt="consent",
            access_type="offline",
            open_browser=open_browser,
            timeout_seconds=timeout_seconds,
        )
    except Exception as exc:
        hint = ""
        if is_web_client:
            hint = (
                "\n你在 Google Cloud 里创建的是 Web application 客户端，需要在 "
                "Authorized redirect URIs 里添加 http://localhost:8080/ 后再试。"
            )
        raise SystemExit(f"YouTube 授权失败：{exc}{hint}") from exc
    token_file.parent.mkdir(parents=True, exist_ok=True)
    token_file.write_text(credentials.to_json(), encoding="utf-8")
    log.info("YouTube 授权成功，token 已保存：%s", token_file)
    return credentials


def _authorized_http(credentials, settings: StudioSettings):
    import httplib2
    from google_auth_httplib2 import AuthorizedHttp

    proxy = settings.youtube.proxy or os.environ.get("HTTPS_PROXY") or os.environ.get("HTTP_PROXY") or ""
    if proxy:
        http = httplib2.Http(proxy_info=httplib2.proxy_info_from_url(proxy), timeout=120)
    else:
        http = httplib2.Http(timeout=120)
    # 308 是 resumable upload 的“继续上传”状态，不能被 httplib2 当成重定向
    http.redirect_codes = tuple(code for code in http.redirect_codes if code != 308)
    return AuthorizedHttp(credentials, http=http)


def build_youtube(credentials, settings: StudioSettings):
    from googleapiclient.discovery import build

    return build("youtube", "v3", http=_authorized_http(credentials, settings), cache_discovery=False)


def check_channel(settings: StudioSettings) -> dict[str, Any]:
    """校验 token 并打印当前授权的 YouTube 频道。"""
    credentials = get_credentials(settings, interactive=False)
    youtube = build_youtube(credentials, settings)
    response = youtube.channels().list(
        part="snippet,statistics,contentDetails",
        mine=True,
    ).execute()
    items = response.get("items") or []
    if not items:
        raise SystemExit("授权成功，但当前 Google 账号下没有 YouTube 频道。")
    item = items[0]
    snippet = item.get("snippet") or {}
    statistics = item.get("statistics") or {}
    content = item.get("contentDetails") or {}
    uploads = ((content.get("relatedPlaylists") or {}).get("uploads") or "")
    print("已授权 YouTube 频道：")
    print(f"  名称：{snippet.get('title', '')}")
    print(f"  频道 ID：{item.get('id', '')}")
    print(f"  订阅数：{statistics.get('subscriberCount', '未公开')}")
    print(f"  视频数：{statistics.get('videoCount', '-')}")
    print(f"  上传列表：{uploads}")
    return item


def _payload(project: Project) -> dict[str, Any]:
    settings = project.settings
    youtube = settings.youtube
    tags = project.tags()
    # YouTube tags 总长度上限 500 字符
    kept: list[str] = []
    total = 0
    for tag in tags:
        if total + len(tag) + 1 > 480:
            break
        kept.append(tag)
        total += len(tag) + 1
    return {
        "snippet": {
            "title": project.title()[:100],
            "description": project.description()[:5000],
            "tags": kept,
            "categoryId": str(youtube.category_id),
            "defaultLanguage": youtube.language or "en",
        },
        "status": {
            "privacyStatus": youtube.privacy_status or "private",
            "selfDeclaredMadeForKids": bool(youtube.self_declared_made_for_kids),
        },
    }


def publish(project: Project, dry_run: bool = True) -> dict[str, Any]:
    settings = project.settings
    if not dry_run and project.meta.get("commentary") and not project.meta.get("commentary", {}).get("rights_confirmed"):
        raise SystemExit(
            "该项目是评论/文化解读二创，但尚未确认素材授权与合规："
            "请先人工检查原作者的转载/二创许可、音乐/模型/动作授权，"
            "确认后在 project.json 的 commentary.rights_confirmed 设为 true 再上传。"
        )
    video_path = project.final_path
    cover_path = project.cover_path() or (project.root / "cover" / "cover.jpg")
    if not video_path.exists():
        raise SystemExit(f"成片不存在：{video_path}，请先运行 build。")
    if not cover_path.exists():
        raise SystemExit(f"封面不存在：{cover_path}，请先生成封面。")

    payload = _payload(project)
    if dry_run:
        print(json.dumps({**payload, "video": str(video_path), "thumbnail": str(cover_path)}, ensure_ascii=False, indent=2))
        log.info("dry-run：未上传 YouTube。确认无误后加 --yes。")
        return payload

    from googleapiclient.http import MediaFileUpload

    credentials = get_credentials(settings, interactive=False)
    youtube = build_youtube(credentials, settings)

    media = MediaFileUpload(str(video_path), chunksize=8 * 1024 * 1024, resumable=True, mimetype="video/mp4")
    request = youtube.videos().insert(
        part="snippet,status",
        body=payload,
        media_body=media,
        notifySubscribers=True,
    )

    log.info("开始上传 YouTube：%s", video_path)
    response = None
    while response is None:
        status, response = request.next_chunk()
        if status:
            log.info("上传进度：%d%%", int(status.progress() * 100))

    video_id = response.get("id", "")
    log.info("YouTube 上传完成：%s https://youtu.be/%s", video_id, video_id)

    try:
        youtube.thumbnails().set(
            videoId=video_id,
            media_body=MediaFileUpload(str(cover_path), mimetype="image/jpeg"),
        ).execute()
        log.info("缩略图已设置")
    except Exception as exc:
        log.warning("缩略图设置失败（视频已上传）：%s", exc)

    playlist_id = settings.youtube.playlist_id
    if playlist_id:
        try:
            youtube.playlistItems().insert(
                part="snippet",
                body={
                    "snippet": {
                        "playlistId": playlist_id,
                        "resourceId": {"kind": "youtube#video", "videoId": video_id},
                    }
                },
            ).execute()
            log.info("已加入播放列表：%s", playlist_id)
        except Exception as exc:
            log.warning("加入播放列表失败：%s", exc)

    result = {
        "video_id": video_id,
        "url": f"https://youtu.be/{video_id}",
        "title": payload["snippet"]["title"],
        "privacy": payload["status"]["privacyStatus"],
    }
    project.publish_result_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    log.info("投稿结果：%s", result["url"])
    return result
