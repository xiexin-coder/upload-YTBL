# press — 一分钟产品教程 · 剪辑与发布工作流

> 副业向流水线：把「一个产品」做成 60 秒横屏教程（中英双版），AI 生成 B 站 / YouTube 的标题、简介、标签与置顶评论，半自动发布（人工确认后一键上传）。

## 1. 工作流

```
选题/产品 → 抓官方文档(research) → 写 60s 脚本与双语文案(script) → 渲染成片(produce)
        → AI 发布文案(meta) → 人工检查(check) → 发布(publish) → 数据复盘(track)
```

状态机（存于 `press/press.db` 的 `jobs.stage`）：
`draft → researched → scripted → rendered → meta_ready → approved → published → tracked`

当前版本已落地：**作业管理 / AI 文案(meta) / 封面 / 检查单(check) / B 站与 YouTube 发布适配器**。
规划中（下一阶段）：research 抓取、script 生成、produce 数据驱动渲染（把 `film-project/tutorial` 模板参数化）。

## 2. 快速开始

在 `E:\Y2B-auto` 目录执行（Python 3.13 或 3.12 均可；依赖已安装，FFmpeg 用系统 PATH）：

```bat
:: 1) 新建作业
python -m press new --product "Google Cloud" --docs https://docs.cloud.google.com/run/docs/quickstarts/build-and-deploy/deploy-nodejs-service --slug google-cloud

:: 2) 把该产品的 60 秒脚本放进作业目录（copy.json / narration.json / 成片 output/zh.mp4,en.mp4）

:: 3) AI 生成双平台发布文案（中英各一套，含 B站/YouTube）
python -m press meta google-cloud

:: 4) 从成片抽帧做封面
python -m press cover google-cloud

:: 5) 上架前检查单（--online 会实测 B站登录态与 YouTube 令牌）
python -m press check google-cloud --online

:: 6) 先 dry-run 预览将要提交的内容（默认就是 dry-run，不会上传）
python -m press publish google-cloud --platform bilibili --lang zh
python -m press publish google-cloud --platform youtube --lang en

:: 7) 确认无误后真上传（半自动闸门：必须显式 --yes）
python -m press publish google-cloud --platform bilibili --lang zh --yes
python -m press publish google-cloud --platform youtube --lang en --yes
```

`status` 查看所有作业与阶段：`python -m press status`

## 3. 作业目录布局

```
press/projects/<slug>/
  job.json            作业配置：product / docs_url / languages / targets(bilibili.tid, youtube.category_id)
  copy.json           60 秒画面文案 { "zh": {77 个文本 key}, "en": {...} }（对应模板 data-t）
  narration.json      旁白分段（start / max_dur / text）与音色
  script.md           逐段时间轴与依据（事实核查）
  factcheck.md        文案→来源对照
  output/zh.mp4, en.mp4     成片（1920x1080 30fps 60s）
  output/cover-zh.jpg, cover-en.jpg   封面（发布用）
  meta.zh.json / meta.en.json         AI 生成的双平台文案 + 校验告警
  publish.json        发布历史（本地留档；权威记录在 press.db）
```

### meta.<lang>.json 结构

```json
{
  "lang": "zh",
  "platforms": {
    "bilibili": { "title": "...", "description": "...", "tags": ["..."], "pinned_comment": "...", "dynamic": "..." },
    "youtube":  { "title": "...", "description": "...", "tags": ["..."], "pinned_comment": "..." }
  },
  "warnings": ["自动补齐的非官方声明 / 截断记录"]
}
```

## 4. 平台参数与合规闸门

| 平台 | 限制 | 默认参数 |
|---|---|---|
| B 站 | 标题 ≤80 字；简介 ≤2000 字；标签 ≤10 个且每个 ≤20 字 | 分区 `tid=231`（科技→计算机技术，软件类可改 230）；原创投稿；禁止转载；不带活动话题 |
| YouTube | 标题 ≤100 字符；简介 ≤5000 字符；标签 ≤15 个且总长 ≤480 | `categoryId=28`（Science & Technology）；`privacyStatus=public`；`defaultLanguage` 中文 `zh-Hans` / 英文 `en` |

`steps/meta.py` 在模型输出后强制执行并自动修补：
1. 标题/简介/标签长度截断；
2. 简介必须含**官方文档链接**；
3. 简介必须含**章节时间轴**（`0:00` 起，对齐模板时间轴）；
4. 简介必须含**非官方 + AI 配音声明**；
5. 置顶评论必须含**非官方**字样并限制 1000 字；
6. 提示词禁止编造事实/价格/绝对化用语，事实素材仅来自 `copy.json` + `narration.json` + `factcheck.md`。

> 发布前务必人工确认一遍检查单；YouTube 上传后需在 Studio 里设置受众（是否含合成内容声明）；B 站投稿页需勾选「AI 生成」相关声明（不同时期入口名称可能变化）。置顶评论目前是草稿，需在平台手动发布。

## 5. 凭证与外部依赖

| 能力 | 来源 | 现状 |
|---|---|---|
| LLM（文案） | `E:\Y2B-auto\config\config.json` 的 `OPENAI_API_KEY/BASE_URL/MODEL_NAME`（DeepSeek）；可用 `PRESS_LLM_*` 环境变量覆盖 | 实测可用 |
| B 站上传 | `cookies/bili_cookies.json` + `press/vendor/modules`（bili_sdk，已从旧 `_internal` 迁入） | Cookie 实测有效 |
| YouTube 上传 | `studio/credentials/client_secret.json` + `token.json`（精简后的 studio 仅负责授权） | 需重新授权一次 |
| 渲染工具 | FFmpeg：`press/config.py` 优先用项目内 `ffmpeg/`，否则回退系统 PATH | 系统 ffmpeg 9.0.2 |
| Python 依赖 | `google-auth google-auth-oauthlib google-auth-httplib2 google-api-python-client pycryptodomex curl_cffi qrcode PySocks` | 已安装 |

重新授权 YouTube：双击 `studio\auth_youtube.bat`（自动开浏览器登录并校验频道），或 `cd studio && python auth_youtube.py`。

**YouTube refresh token 7 天过期说明**：OAuth 应用为 External + Testing 时 refresh token 约 7 天失效。
- 个人 Gmail 项目没有 Internal 选项；把「Google Auth Platform → 受众」的应用从 Testing **发布到 Production（未验证即可）**，refresh token 长期有效（首次授权会提示未验证，点「高级 → 继续」；上限 100 用户，自用足够）。
- Workspace 组织项目可直接把 User Type 设为 **Internal**。
- 改完之后再跑一次 `studio\auth_youtube.bat` 换发长效 token。

## 6. 目录结构（2026-12-26 精简后，约 31MB）

```
E:\Y2B-auto\
  press\                核心工作流（config/store/llm/jobs/checklist/cli + steps + publish + vendor B站SDK）
  studio\               YouTube 授权子集：auth_youtube.py/.bat、config.json、credentials/、studio 包 4 个文件
  film-project\         仅保留 tutorial\（60 秒模板 index.html、make_audio.py、make_subs.py、check.mjs、assets）
  config\config.json    旧主程序配置，仅作 LLM 密钥来源
  cookies\bili_cookies.json
  .workbuddy\           项目记忆 + backup\（清理前的小文件备份）
```

已清理：Y2A-Auto 主程序及 `_internal`、本地 `ffmpeg/`、`studio` 的模型/素材/旧工程、`film-project` 旧成片与中间产物、`trend_radar/`、`downloads/`、`temp/`、旧空间副本。
