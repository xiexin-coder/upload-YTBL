# Google Cloud · Cloud Run 60 秒教程片（脚本与事实核查）

公式：**结果展示 → 3 步操作 → 一个避坑提醒 → 下一步扩展**
成片规格：60.0s · 1920×1080 · 30fps · H.264 + AAC 立体声（中英双版）· 非官方教程演示（片中已标注）

## 时间轴

| 时间 | 公式模块 | 画面 | 旁白（中文版） | 依据（官方原文） |
|---|---|---|---|---|
| 0:00–0:10 | **结果展示** | 浏览器窗口打开 `https://helloworld-xxxx.run.app`，页面显示 `Hello World!`（Node.js + Express）；左下绿色 `Success: You deployed a Node.js web app to Cloud Run.`；底部命令 `gcloud run deploy --source .` | 先看结果：一个 Hello World 网页，已经跑在 Cloud Run 上，打开服务网址就能访问。 | Quickstart 页：用一条命令构建并部署 Hello World Web 应用；从源码部署自动构建 Dockerfile；成功输出 `Success: You deployed a Node.js web app to Cloud Run.`；在浏览器打开服务 URL 访问。示例 `index.js` 输出 `Hello ${name}!`（默认 `World`） |
| 0:10–0:17.5 | **3 步 · Step 1** 初始化 CLI | 终端打字 `gcloud init` → `✓ gcloud CLI 已初始化`；`gcloud config set project PROJECT_ID` → `✓ 已选定项目 PROJECT_ID`；左侧提示旧版先 `gcloud components update` | 第一步，装好并初始化 gcloud CLI，再创建或选好一个项目。 | Before you begin：安装 Google Cloud CLI；Note：已有安装先运行 `gcloud components update`；`gcloud init`；创建/选择项目（`gcloud projects create PROJECT_ID` / `gcloud config set project PROJECT_ID`） |
| 0:17.5–0:25 | **3 步 · Step 2** 启用 API | 终端打字 `gcloud services enable run.googleapis.com cloudbuild.googleapis.com`；两张卡片点亮 `Cloud Run Admin API ✓` / `Cloud Build API ✓` | 第二步，启用 Cloud Run 和 Cloud Build 两个 API。 | Before you begin：`gcloud services enable run.googleapis.com cloudbuild.googleapis.com`；"After the Cloud Run Admin API is enabled, the Compute Engine default service account is automatically created." |
| 0:25–0:38 | **3 步 · Step 3** 从源码部署 | 终端 `~/helloworld $ gcloud run deploy --source .`；提示行逐一出现：服务名（默认 helloworld）→ 回车；启用额外 API？→ y；选择区域 → europe-west1；允许公开访问？→ y；绿色成功条 + 服务网址 | 第三步，在源码目录运行 gcloud run deploy --source .，自动构建镜像，提示一路按 y，就能拿到服务网址。 | Deploy to Cloud Run from source：在源码目录执行 `gcloud run deploy --source .`；service name 回车接受默认名（例如 helloworld）；提示启用额外 API 按 y；选区域（例如 europe-west1）；提示创建仓库按 y；提示允许公开访问按 y；等待完成，命令行显示服务 URL |
| 0:38–0:48 | **一个避坑提醒** | 红色避坑卡：两条提示（启用额外 API，例如 Artifact Registry；在所选区域创建仓库）右侧 `n ✗` 划掉、`y ✓` 点亮；流程条：按 y → 启用 Artifact Registry → 创建仓库 → 继续构建并部署 | 避坑提醒：部署时如果提示启用额外 API，比如 Artifact Registry，或者要创建仓库，记得按 y，不要按 n。 | 官方原文："If you are prompted to enable additional APIs on the project, for example, the Artifact Registry API, respond by pressing y." / "If you are prompted to create a repository in the specified region, respond by pressing y."（"按 n 会跳过/不创建、部署无法继续" 系按官方指引的流程推论） |
| 0:48–0:54.5 | **下一步扩展** | 四张卡片：继续开发 Cloud Run 服务 / 构建容器 / 本地测试服务 / 从源码部署下一个版本；底部清理条 `gcloud projects delete PROJECT_ID`（删除项目停止计费；闲置 Cloud Run 不计费，但 Artifact Registry 存镜像可能收费） | 之后可以继续开发、本地测试；用完记得删掉测试项目，避免计费。 | What's next：Developing Cloud Run services / Building Containers / Test a Cloud Run service locally / Deploying from source code；Clean up：Artifact Registry 仓库存储可能收费，删除项目可停止全部计费（`gcloud projects delete PROJECT_ID`） |
| 0:54.5–1:00 | **收尾** | 角色 + Google Cloud Logo + "60 秒上手 Cloud Run" + 步骤回顾 + `docs.cloud.google.com` + "非官方教程演示 · 步骤与文案依据 Google Cloud 官方文档" | 完整教程在 docs.cloud.google.com，一分钟上手 Cloud Run。 | 官方文档站 `docs.cloud.google.com` |

## 声音与素材

- **旁白**：edge-tts 免费神经语音（中文 `zh-CN-XiaoxiaoNeural` / 英文 `en-US-AriaNeural`），分 7 段逐段校验时长并自动选择语速档位，零重叠。
- **配乐**：Python 标准库合成的 80 BPM 原创曲目（C–G–Am–F）与界面音效，零版权依赖；旁白时配乐自动闪避。
- **画面**：自绘 HTML 动画（`tutorial/index.html`），角色复用 felt 毛绒玩偶素材（`cloud / star / blob / cushion`）；无外部图片素材除 Google Cloud 官方 Logo。
- **字幕**：`subs.js` 按实际旁白时长生成，与旁白同步显示在画面底部。

## 事实核查备注
- 画面中的 URL `https://helloworld-xxxx.run.app` 为排版占位示例（官方仅说明成功后会打印服务 URL），旁白未声称具体域名。
- 结尾明确标注「非官方教程演示」，避免被当作 Google 官方素材。
- 全部命令、提示项、成功文案与下一步链接均来自：
  - https://docs.cloud.google.com/run/docs/quickstarts/build-and-deploy/deploy-nodejs-service
  - https://docs.cloud.google.com/docs/get-started
