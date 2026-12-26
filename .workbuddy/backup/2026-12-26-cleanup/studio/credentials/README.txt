把 Google Cloud 的 OAuth 客户端配置放在这里，命名为 client_secret.json。

方式 A：Desktop app（推荐）
- 如果列表里有 Download JSON 按钮，下载后改名为 client_secret.json
- 没有下载按钮但知道 Client ID / Secret，可以直接运行：
    cd E:\Y2B-auto\studio
    python set_youtube_client.py
  按提示粘贴 ID 和 Secret，会自动生成 client_secret.json

方式 B：Web application（没有 Download JSON 按钮时常见）
- 先在该 OAuth 客户端的 Authorized redirect URIs 里添加：http://localhost:8080/
- 然后运行：
    python set_youtube_client.py --type web
  按提示粘贴 ID 和 Secret

授权：
    python auth_youtube.py
校验：
    python auth_youtube.py --check

授权成功后生成 token.json，不要把它提交到公开仓库。

自动刷新：
- 计划任务 Y2A-YouTube-TokenWatch 每 6 小时运行 token_watch.py
- 状态：token_status.json
- 日志：..\logs\youtube_token.log
