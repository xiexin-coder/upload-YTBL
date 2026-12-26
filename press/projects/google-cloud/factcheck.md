# Fact check — Google Cloud 40-second quickstart highlight film

All on-screen product claims were checked against the official pages captured on 2026-12-26.
Sources:
- **S1** = https://docs.cloud.google.com/docs/get-started
- **S2** = https://docs.cloud.google.com/run/docs/quickstarts/build-and-deploy/deploy-nodejs-service

| Claim (EN / ZH) | Source | Status |
|---|---|---|
| "Get started with Google Cloud" / 「从零开始 Google Cloud」 | S1 (page title & H1) | Verified |
| "Create an account, then run, test, and deploy workloads." / 「创建账号，即可运行、测试并部署工作负载。」 | S1 ("Start by creating a Google Cloud account... to run, test, and deploy workloads.") | Verified |
| "$300 in free credits and free usage of 20+ products on signup" / 「注册即获 $300 免费额度与 20+ 产品免费用量」 | S1 hero + S2 "Before you begin" step 1 ("New customers also get $300 in free credits to run, test, and deploy workloads.") | Verified (exact scope quoted) |
| Setup steps by job function: IT administration, FinOps, Security engineering, DevOps engineering, Application development, Data analysis | S1 "Start your platform setup" | Verified |
| "Set up by role. Deploy workloads." / 「按角色选路径，部署真实负载」 | S1 + S2 | Verified |
| "Install the Google Cloud CLI" / 安装 Google Cloud CLI | S2 "Before you begin" step 2 | Verified |
| Enable `run.googleapis.com` and `cloudbuild.googleapis.com` | S2 "Before you begin" step 10 | Verified |
| `gcloud run deploy --source .` | S2 "Deploy to Cloud Run from source" step 1 | Verified |
| "Deploy from source builds the container image automatically" / 「从源码部署会自动构建容器镜像」 | S2 ("Deploy from source automatically builds a container image from source code and deploys it."; "Cloud Run automatically builds a Dockerfile for you") | Verified |
| "Success: You deployed a Node.js web app to Cloud Run." | S2 success banner | Verified |
| "Open the service URL in a web browser." / 「在浏览器打开服务 URL 即可访问」 | S2 step 2 | Verified |
| "Start free" CTA / 「免费开始」 | S1 & S2 CTA button | Verified |
| All screenshots on the wall / peeks / results / proof cards | Captured directly from S1 and S2 | Verified (real official UI) |

**Editorial / concept elements (not product claims)**
- Five felt crew characters, team chat, editor workspace, and the hype sticker struck by the fact-checker are the skill's concept framing; `conceptLabel` is kept on ("Concept film" / 「概念演示」) because Google Cloud is a third-party product.
- Crew jokes are about making the film, not about the product.

**To check before publishing**
- Free-credit offers and product eligibility can change; re-check S1/S2 before any public release.
- This video has no music or voiceover (silent preview build, 120 BPM grid only).
