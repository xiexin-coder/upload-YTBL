"""press 命令行入口。

用法（在 E:\\Y2B-auto 目录）：
  python -m press status
  python -m press new --product "Google Cloud" --docs https://... --slug google-cloud
  python -m press meta google-cloud
  python -m press cover google-cloud
  python -m press check google-cloud --online
  python -m press publish google-cloud --platform bilibili --lang zh            # dry-run
  python -m press publish google-cloud --platform bilibili --lang zh --yes      # 真发布
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import checklist
from .config import ensure_dirs, PROJECTS_DIR
from .jobs import create_job, list_job_dirs, load_job, make_cover
from .publish import bilibili as bili_pub
from .publish import youtube as yt_pub
from .steps import meta as meta_step
from .store import get_publishes, list_jobs, record_publish, set_stage, upsert_job


def cmd_status(args: argparse.Namespace) -> int:
    jobs = list_jobs()
    if not jobs:
        print("还没有作业。用 python -m press new 创建一个。")
        return 0
    print(f"{'slug':<22}{'stage':<12}{'product':<26}updated_at")
    for j in jobs:
        print(f"{j['slug']:<22}{j['stage']:<12}{j['product'][:24]:<26}{j['updated_at']}")
    return 0


def cmd_new(args: argparse.Namespace) -> int:
    ensure_dirs()
    langs = [x.strip() for x in (args.langs or "zh,en").split(",") if x.strip()]
    job = create_job(args.product, args.docs or "", slug=args.slug, languages=langs)
    upsert_job(job.slug, job.product, job.docs_url, "draft", {})
    print(f"已创建作业：{job.dir}")
    print("下一步：把该产品的 60 秒脚本拷贝成 copy.json / narration.json，放到作业目录，再运行：")
    print(f"  python -m press meta {job.slug}")
    return 0


def cmd_meta(args: argparse.Namespace) -> int:
    job = load_job(args.job)
    langs = [x.strip() for x in args.langs.split(",")] if args.langs else None
    results = meta_step.generate(job, langs)
    if not results:
        print("没有生成任何文案（缺少 copy.json 或语言不匹配）")
        return 1
    set_stage(job.slug, "meta_ready")
    for lang, doc in results.items():
        print(f"\n===== {lang} =====")
        for platform in ("bilibili", "youtube"):
            pm = doc["platforms"][platform]
            print(f"[{platform}] 标题：{pm['title']}")
            print(f"          标签：{', '.join(pm['tags'])}")
            print(f"          置顶评论：{pm['pinned_comment'][:120]}{'...' if len(pm['pinned_comment']) > 120 else ''}")
        for w in doc.get("warnings") or []:
            print(f"  [警告] {w}")
        print(f"  已写入 {job.meta_file(lang)}")
    return 0


def cmd_cover(args: argparse.Namespace) -> int:
    job = load_job(args.job)
    for lang in job.languages:
        if lang not in job.copy():
            continue
        v = job.video(lang)
        if not v.exists():
            print(f"[{lang}] 视频不存在：{v}")
            continue
        c = job.cover(lang)
        ok = make_cover(v, c, at=args.at)
        print(f"[{lang}] 封面 {'已生成' if ok else '生成失败'}：{c}")
    return 0


def cmd_check(args: argparse.Namespace) -> int:
    job = load_job(args.job)
    items = checklist.build(job, online=args.online)
    checklist.print_checklist(items)
    return 0 if all(it["ok"] for it in items) else 1


def cmd_publish(args: argparse.Namespace) -> int:
    job = load_job(args.job)
    lang = args.lang or "zh"
    doc = job.load_meta(lang)
    if not doc:
        raise SystemExit(f"缺少 {lang} 文案：先运行 python -m press meta {job.slug}")
    pm = (doc.get("platforms") or {}).get(args.platform)
    if not pm:
        raise SystemExit(f"文案里没有 {args.platform} 平台数据")

    existing = [p for p in get_publishes(job.slug) if p["platform"] == args.platform and p["language"] == lang]
    dry_run = not args.yes
    if existing and not dry_run and not args.force:
        raise SystemExit(
            f"已发布过（{existing[0]['url'] or existing[0]['video_id']}），为避免重复发布已中止；确认重发加 --force"
        )

    if args.platform == "bilibili":
        payload = bili_pub.publish(job, lang, pm, dry_run=dry_run)
    else:
        payload = yt_pub.publish(job, lang, pm, dry_run=dry_run, privacy=args.privacy or None)

    if dry_run:
        print(f"\n===== DRY-RUN {args.platform.upper()} / {lang}（未实际上传）=====")
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        print("\n确认无误后加 --yes 真发布。")
        return 0

    if args.platform == "bilibili":
        vid, url = bili_pub.result_to_record(job, lang, payload)
        title = payload.get("title", "")
    else:
        vid, url = payload.get("video_id", ""), payload.get("url", "")
        title = (payload.get("payload", {}).get("snippet", {}) or {}).get("title", "")

    record_publish(job.slug, lang, args.platform, vid, url, title, payload)
    pubfile = job.dir / "publish.json"
    hist = json.loads(pubfile.read_text(encoding="utf-8-sig")) if pubfile.exists() else []
    hist.append({"platform": args.platform, "language": lang, "video_id": vid, "url": url, "title": title})
    pubfile.write_text(json.dumps(hist, ensure_ascii=False, indent=2), encoding="utf-8")
    set_stage(job.slug, "published")
    print(f"\n发布完成：{args.platform}/{lang} -> {url or vid or payload.get('result')}")
    return 0


def cmd_tracks(args: argparse.Namespace) -> int:
    """列出项目目录但没有登记到状态库的作业。"""
    for j in list_job_dirs():
        print(j.slug, j.product)
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="python -m press", description="一分钟产品教程 · 剪辑与发布工作流")
    sub = p.add_subparsers(dest="command", required=True)

    sub.add_parser("status", help="查看作业与阶段").set_defaults(func=cmd_status)

    p_new = sub.add_parser("new", help="新建工序作业")
    p_new.add_argument("--product", required=True)
    p_new.add_argument("--docs", default="")
    p_new.add_argument("--slug", default="")
    p_new.add_argument("--langs", default="zh,en")
    p_new.set_defaults(func=cmd_new)

    p_meta = sub.add_parser("meta", help="AI 生成双平台发布文案（标题/简介/标签/置顶评论）")
    p_meta.add_argument("job")
    p_meta.add_argument("--langs", default="")
    p_meta.set_defaults(func=cmd_meta)

    p_cover = sub.add_parser("cover", help="从成片抽帧生成封面")
    p_cover.add_argument("job")
    p_cover.add_argument("--at", type=float, default=5.0)
    p_cover.set_defaults(func=cmd_cover)

    p_check = sub.add_parser("check", help="上架前检查单")
    p_check.add_argument("job")
    p_check.add_argument("--online", action="store_true", help="联网实测 B 站 Cookie / YouTube 令牌")
    p_check.set_defaults(func=cmd_check)

    p_pub = sub.add_parser("publish", help="发布到 B 站或 YouTube（默认 dry-run）")
    p_pub.add_argument("job")
    p_pub.add_argument("--platform", required=True, choices=["bilibili", "youtube"])
    p_pub.add_argument("--lang", default="zh")
    p_pub.add_argument("--yes", action="store_true", help="确认实际上传")
    p_pub.add_argument("--force", action="store_true", help="已发布过也强制重发")
    p_pub.add_argument("--privacy", default="", help="YouTube 隐私：public/unlisted/private")
    p_pub.set_defaults(func=cmd_publish)

    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except SystemExit as exc:
        msg = str(exc.code) if exc.code not in (0, None) else ""
        if msg:
            print(f"[错误] {msg}")
            return 1
        return 0


if __name__ == "__main__":
    sys.exit(main())
