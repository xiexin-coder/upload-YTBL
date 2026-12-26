"""上架前检查单：成片、封面、AI 文案合规与平台授权状态。"""
from __future__ import annotations

from typing import Any

from .config import LIMITS
from .jobs import Job
from .publish import bilibili as bili_pub
from .publish import youtube as yt_pub
from .store import get_publishes


def _size_mb(path) -> float:
    return round(path.stat().st_size / 1024 / 1024, 2) if path.exists() else 0.0


def build(job: Job, online: bool = False) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []

    def add(section: str, name: str, ok: bool, detail: str = "") -> None:
        items.append({"section": section, "name": name, "ok": ok, "detail": detail})

    # 成片与封面
    for lang in job.languages:
        if lang not in job.copy():
            continue
        v = job.video(lang)
        add(f"成片[{lang}]", "视频文件", v.exists() and v.stat().st_size > 1_000_000,
            f"{v.name} {_size_mb(v)}MB" if v.exists() else "缺失")
        c = job.cover(lang)
        add(f"成片[{lang}]", "封面", c.exists(), f"{c.name} {_size_mb(c)}MB" if c.exists() else "缺失（python -m press cover <slug>）")

    # 文案
    for lang in job.languages:
        doc = job.load_meta(lang)
        if not doc:
            add(f"文案[{lang}]", "meta 文件", False, "缺失（python -m press meta <slug>）")
            continue
        for platform in ("bilibili", "youtube"):
            pm = (doc.get("platforms") or {}).get(platform) or {}
            lim = LIMITS[platform]
            title = str(pm.get("title") or "")
            desc = str(pm.get("description") or "")
            tags = pm.get("tags") or []
            ok = bool(title) and len(title) <= lim["title"] and bool(desc) and bool(tags)
            add(f"文案[{lang}/{platform}]", "标题/简介/标签", ok,
                f"标题 {len(title)}/{lim['title']} 字；简介 {len(desc)}/{lim['description']}；标签 {len(tags)} 个")
            low = desc.lower()
            disc_ok = (("非官方" in desc) if lang == "zh" else ("unofficial" in low)) and ("ai" in low or "合成" in desc or "人工智能" in desc)
            add(f"文案[{lang}/{platform}]", "非官方 + AI 声明", disc_ok, "简介已含声明" if disc_ok else "缺声明")
            chap_ok = "0:00" in desc or "00:00" in desc
            add(f"文案[{lang}/{platform}]", "章节时间轴", chap_ok, "已含" if chap_ok else "缺章节")

    # 平台授权
    ok, msg = bili_pub.check_login() if online else (True, "未联网校验（加 --online 实测）")
    add("平台[B站]", "Cookie 登录态", ok, msg)
    ok, msg = yt_pub.check_auth(online=online)
    add("平台[YouTube]", "OAuth 授权与依赖", ok, msg)

    # 发布记录
    pubs = get_publishes(job.slug)
    if pubs:
        for p in pubs:
            add("已发布", f"{p['platform']}/{p['language']}", True, f"{p['url'] or p['video_id'] or '(无链接)'} @ {p['created_at']}")
    else:
        add("已发布", "记录", True, "尚无发布记录")

    return items


def print_checklist(items: list[dict[str, Any]]) -> None:
    last = ""
    for it in items:
        if it["section"] != last:
            print(f"\n[{it['section']}]")
            last = it["section"]
        mark = "OK " if it["ok"] else "!! "
        print(f"  {mark} {it['name']}: {it['detail']}")
    bad = sum(1 for it in items if not it["ok"])
    print(f"\n汇总：{len(items) - bad} 项通过，{bad} 项待处理")
