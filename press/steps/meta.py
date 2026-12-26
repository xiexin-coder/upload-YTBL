"""阶段：AI 生成双平台发布文案（标题 / 简介 / 标签 / 置顶评论 / B 站动态）。

事实只允许来自作业素材（画面文案 copy.json + 旁白 narration.json + factcheck.md）；
生成后做硬限制校验与自动补齐（章节、非官方声明、链接、长度截断）。
"""
from __future__ import annotations

import datetime
import json
import re
from typing import Any

from ..config import LIMITS, TIMELINE
from ..jobs import Job
from ..llm import chat_json

TIMELINE_EN = [
    ("0:00", "The result"),
    ("0:10", "3 steps"),
    ("0:38", "Pitfall to avoid"),
    ("0:48", "What's next"),
    ("0:54", "Wrap-up"),
]

SYSTEM_PROMPT = """你是一个做了 5 年 B 站科技区和 YouTube 教程频道的运营编导。现在要为一支 60 秒的「产品快速上手教程」短视频写发布文案（标题、简介、标签、置顶评论、B 站动态）。

硬性要求：
1. 事实红线：只能使用用户提供的素材（画面文案、旁白、事实核查）。不得新增任何数据、价格、版本号、效果承诺。禁用「最强」「第一」「保证」「永久免费」「100%」等绝对化用语。
2. 身份：这是非官方教程演示，不能写得像官方出品；简介与置顶评论必须明确写出「非官方教程」，并注明旁白为 AI 合成。
3. 标题：有信息量，点出「结果 + 省时」；不做标题党，不堆 emoji（最多 1 个）。B 站标题 ≤ 80 字符（无论中英文）；YouTube 标题 ≤ 100 字符。两个平台标题都要一眼看出「哪个产品 + 得到什么结果」。
3.1 语言统一：目标语言为简体中文时，B 站与 YouTube 两个平台的标题、简介、置顶评论都用简体中文；目标语言为 English 时，两个平台全部用英文。
4. B 站简介结构：① 一句钩子 ② 这集讲什么（2-3 点，可用「·」列表）③ 章节时间轴（必须使用给定时间轴，格式 `00:00 结果展示`）④ 官方文档链接 ⑤ 非官方 + AI 配音声明。
5. YouTube 简介结构：前两行是钩子（会出现在搜索结果里）；然后是 What you'll learn、Chapters（同一时间轴）、Commands / Links、官方文档链接、Disclaimer（英文：unofficial, AI narration, based on official docs）。
6. 标签：B 站 ≤ 10 个、每个 ≤ 20 字，中文为主、包含产品名与品类词；YouTube tags ≤ 15 个、英文为主，总字符 ≤ 480。不要带 # 号。
7. 置顶评论：像真人补充一条实用信息（一条关键命令 / 一个常见坑 / 文档链接），并邀请观众留言反馈；B 站用中文、YouTube 用英文；简短带一句「非官方教程，AI 配音」说明。不放广告、不引流站外。
8. 只输出一个 JSON 对象，不要 Markdown 代码块，结构固定：
{"bilibili":{"title":"","description":"","tags":[],"pinned_comment":"","dynamic":""},
 "youtube":{"title":"","description":"","tags":[],"pinned_comment":""}}"""


def _timeline_lines(lang: str, markdown: bool = False) -> list[str]:
    tl = TIMELINE if lang == "zh" else TIMELINE_EN
    if lang == "zh":
        return [f"00:{m.split(':')[1]} {name}" if m.startswith("0:") else f"{m} {name}" for m, name in tl]
    return [f"{m} {name}" for m, name in tl]


def _chapter_text(lang: str) -> str:
    tl = TIMELINE if lang == "zh" else TIMELINE_EN
    lines = ["Chapters:" if lang == "en" else "章节："]
    for m, name in tl:
        mm = m.zfill(5) if len(m) == 4 else m  # 0:00 -> 00:00
        lines.append(f"{mm} {name}")
    return "\n".join(lines)


def build_prompt(job: Job, lang: str) -> tuple[str, str]:
    copy = job.copy().get(lang, {})
    narration = job.narration().get(lang, [])
    factcheck = job.factcheck()[:5000]
    docs = job.docs_url or ""
    lines = [
        f"目标语言：{'简体中文' if lang == 'zh' else 'English'}",
        f"产品名：{job.product}",
        f"官方文档链接：{docs or '（未提供）'}",
        "",
        "统一时间轴（视频总长 60 秒，章节必须按此写）：",
    ]
    for m, name in (TIMELINE if lang == "zh" else TIMELINE_EN):
        lines.append(f"- {m} {name}")
    lines += ["", "画面文案（按场景 key）："]
    lines.append(json.dumps(copy, ensure_ascii=False, indent=1))
    lines += ["", "旁白分段（含起始秒）："]
    for i, it in enumerate(narration):
        lines.append(f"- [{it.get('start')}s] {it.get('text', '')}")
    if factcheck:
        lines += ["", "事实核查 / 脚本依据（摘录）：", factcheck]
    if lang == "en":
        lines.append("\n请输出英文文案（B 站字段也用英文写，但必须包含 unofficial 与 AI narration 声明）。")
    else:
        lines.append("\n请输出简体中文文案。")
    return SYSTEM_PROMPT, "\n".join(lines)


def _clip(text: str, limit: int) -> str:
    """按词/标点边界截断，避免把英文单词切一半。"""
    text = text.strip()
    if len(text) <= limit:
        return text
    cut = text[: limit - 1]
    for sep in (" | ", "｜", "：", ":", "，", ",", " ", "·"):
        i = cut.rfind(sep)
        if i >= limit * 0.55:
            cut = cut[:i]
            break
    return cut.rstrip(" -|｜·,，:：") + "…"


def _clean_tags(tags: Any) -> list[str]:
    if isinstance(tags, str):
        tags = [t for t in tags.replace("，", ",").replace("#", "").split(",")]
    out: list[str] = []
    for t in tags or []:
        t = str(t).strip().lstrip("#").strip()
        if t and t not in out:
            out.append(t)
    return out


def validate_meta(platform: str, lang: str, data: dict[str, Any], job: Job) -> tuple[dict[str, Any], list[str]]:
    lim = LIMITS[platform]
    warnings: list[str] = []
    d = dict(data or {})

    # 标题
    title = str(d.get("title") or "").strip()
    if not title:
        title = f"{job.product} 60 秒上手" if lang == "zh" else f"{job.product} in 60 seconds"
        warnings.append(f"{platform}.{lang}: 标题为空，已用默认标题")
    if len(title) > lim["title"]:
        warnings.append(f"{platform}.{lang}: 标题超长 {len(title)}>{lim['title']}，已截断")
        title = _clip(title, lim["title"])
    d["title"] = title

    # 描述
    desc = str(d.get("description") or "").strip()
    if not desc:
        warnings.append(f"{platform}.{lang}: 简介为空")
    docs = job.docs_url
    if docs and docs not in desc:
        warnings.append(f"{platform}.{lang}: 简介缺文档链接，已自动追加")
        desc = (desc + "\n\n" + ("官方文档：" if lang == "zh" else "Official docs: ") + docs).strip()

    # 章节
    need_ts = "0:00" in desc or "00:00" in desc
    if not need_ts:
        warnings.append(f"{platform}.{lang}: 简介缺章节时间轴，已自动追加")
        desc = (desc + "\n\n" + _chapter_text(lang)).strip()

    # 非官方 / AI 声明（中英任一表述均可，AI 按词边界匹配避免 detail/wait 误判）
    low = desc.lower()
    has_unofficial = ("非官方" in desc) or ("unofficial" in low)
    has_ai = bool(re.search(r"(?<![a-z])ai(?![a-z])|ai-generated|ai narration|合成|人工智能", low)) or ("合成" in desc)
    if not (has_unofficial and has_ai):
        warnings.append(f"{platform}.{lang}: 简介缺非官方/AI 声明，已自动追加")
        if lang == "zh":
            vendor = str(job.meta.get("vendor") or job.product)
            desc = desc.rstrip() + f"\n\n——\n非官方教程演示：步骤与表述依据 {vendor} 官方文档整理；旁白由 AI 合成，仅供学习参考。"
        else:
            vendor = str(job.meta.get("vendor") or job.product)
            desc = desc.rstrip() + f"\n\n---\nUnofficial tutorial demo, based on {vendor}'s official documentation. Narration is AI-generated; for learning purposes only."
    if len(desc) > lim["description"]:
        warnings.append(f"{platform}.{lang}: 简介超长 {len(desc)}>{lim['description']}，已截断")
        desc = _clip(desc, lim["description"])
    d["description"] = desc

    # 标签
    tags = _clean_tags(d.get("tags"))
    if platform == "bilibili":
        cleaned = []
        for t in tags:
            t = t[: lim["tag_len"]]
            if t not in cleaned:
                cleaned.append(t)
        if len(cleaned) > lim["tags"]:
            warnings.append(f"{platform}.{lang}: 标签过多 {len(cleaned)}>{lim['tags']}，已截断")
            cleaned = cleaned[: lim["tags"]]
        tags = cleaned
    else:
        if len(tags) > lim["tags"]:
            warnings.append(f"{platform}.{lang}: 标签过多 {len(tags)}>{lim['tags']}，已截断")
            tags = tags[: lim["tags"]]
        kept, total = [], 0
        for t in tags:
            if total + len(t) + 1 > lim["tags_total"]:
                warnings.append(f"{platform}.{lang}: 标签总长超 480 字符，已丢弃「{t}」")
                continue
            kept.append(t)
            total += len(t) + 1
        tags = kept
    d["tags"] = tags

    # 置顶评论
    comment = str(d.get("pinned_comment") or "").strip()
    if not comment:
        comment = ("补充：完整步骤见官方文档 " + docs) if lang == "zh" else ("Full steps: " + docs)
    lowc = comment.lower()
    if ("非官方" not in comment) and ("unofficial" not in lowc):
        if lang == "zh":
            comment = comment.rstrip() + "（非官方教程，AI 配音，步骤依据官方文档）"
        else:
            comment = comment.rstrip() + " (Unofficial tutorial, AI narration, steps based on the official docs.)"
    d["pinned_comment"] = comment[:1000]

    if platform == "bilibili":
        d["dynamic"] = str(d.get("dynamic") or "").strip() or d["title"]

    return d, warnings


def generate_language(job: Job, lang: str) -> dict[str, Any]:
    system, user = build_prompt(job, lang)
    raw = chat_json(system, user, temperature=0.75, max_tokens=4096)
    platforms: dict[str, Any] = {}
    warnings: list[str] = []
    for platform in ("bilibili", "youtube"):
        clean, warns = validate_meta(platform, lang, raw.get(platform) or {}, job)
        platforms[platform] = clean
        warnings += warns
    return {
        "lang": lang,
        "generated_at": datetime.datetime.now().isoformat(timespec="seconds"),
        "model": "llm",
        "sources": [job.docs_url] if job.docs_url else [],
        "platforms": platforms,
        "warnings": warnings,
    }


def generate(job: Job, langs: list[str] | None = None) -> dict[str, dict[str, Any]]:
    results: dict[str, dict[str, Any]] = {}
    for lang in langs or job.languages:
        if lang not in job.copy():
            print(f"[SKIP] 作业没有 {lang} 版文案素材")
            continue
        data = generate_language(job, lang)
        job.meta_file(lang).write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        results[lang] = data
    return results
