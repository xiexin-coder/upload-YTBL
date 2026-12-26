#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""一次性 YouTube OAuth 授权 / 校验。

准备：
1. Google Cloud Console 创建项目，启用 YouTube Data API v3
2. 创建 OAuth Client ID（Desktop app），下载 JSON 放到 studio/credentials/client_secret.json
3. Google Auth Platform → 受众：External+Testing 需把账号加入 Test users（refresh token 约 7 天过期）；
   长期使用请把应用发布为 Production（未验证可用，无 7 天过期），Workspace 组织的项目可直接设为 Internal
4. 运行：python auth_youtube.py

浏览器授权后 token 保存到 studio/credentials/token.json，之后 publish --yes 直接用。
校验当前授权频道：python auth_youtube.py --check
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

STUDIO_ROOT = Path(__file__).resolve().parent
if str(STUDIO_ROOT) not in sys.path:
    sys.path.insert(0, str(STUDIO_ROOT))

from studio.config import load_settings  # noqa: E402
from studio.youtube_publish import check_channel, get_credentials  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="YouTube OAuth 授权 / 校验")
    parser.add_argument("--config", default="", help="studio 配置文件")
    parser.add_argument("--check", action="store_true", help="不重新授权，只检查 token 并打印当前频道")
    parser.add_argument("--no-browser", action="store_true", help="不自动打开浏览器，手动复制打印的授权链接")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(message)s", datefmt="%H:%M:%S")
    settings = load_settings(Path(args.config) if args.config else None)

    if args.check:
        check_channel(settings)
        return 0

    get_credentials(settings, interactive=True, open_browser=not args.no_browser)
    check_channel(settings)
    print()
    print("授权完成，接下来可以：")
    print("  python -m press check <slug> --online")
    print("  python -m press publish <slug> --platform youtube --lang en")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
