<div align="center">

# 🎤 面吧 Mianba

**面向互联网求职者的 AI 面试复盘与模拟训练平台**

_上传真实面试录音，AI 自动还原问答、结合你的简历背景，生成更优答案；从复盘到模拟、从简历优化到实战演练，一站式提升你的面试表现。_

<p>
  <img alt="Python" src="https://img.shields.io/badge/Python-3.10+-3776AB?logo=python&logoColor=white">
  <img alt="FastAPI" src="https://img.shields.io/badge/FastAPI-async-009688?logo=fastapi&logoColor=white">
  <img alt="MySQL" src="https://img.shields.io/badge/MySQL-8.0-4479A1?logo=mysql&logoColor=white">
  <img alt="LLM" src="https://img.shields.io/badge/LLM-豆包%20·%20DeepSeek%20·%20通义千问-FF6A00">
</p>

[功能特性](#-功能特性) · [产品形态](#-产品形态) · [技术架构](#-技术架构) · [快速开始](#-快速开始) · [部署](#-部署上线) · [目录结构](#-目录结构)

</div>

---

## 📖 项目简介

**面吧（Mianba）** 是一款专为互联网岗位求职者打造的 **AI 面试辅助工具**。它解决一个核心痛点：

> 面试结束后，你往往记不清面试官到底问了什么、自己答得好不好、下次该怎么改进。

面吧把这件事自动化、结构化：

1. **录音 → 文字**：上传一段面试录音，自动通过 ASR 识别全文并区分「面试官 / 候选人」角色。
2. **文字 → 问答对**：用大模型从对话中提取出每一个面试问题与你的对应回答。
3. **问答 → 优化建议**：结合你上传的**简历 / 项目 / 实习经历**，为每个问题生成更专业的参考答案，并对你的原始回答打分。
4. **复盘 → 实战**：在「模拟面试」中真人语音对练，AI 出题、评分、生成带视频回放的面试报告。

无论是复盘真实面试、打磨简历，还是赛前模拟，面吧都能帮你把每一次面试变成一次可量化的成长。

---

## ✨ 功能特性

### 🎧 面试录音复盘
- **多模型 ASR 识别**：基于火山引擎 Seed ASR（标准版 / 大模型极速版），支持长音频，自动区分说话人角色。
- **智能问答抽取**：从口语化对话中提取面试官的「提问、祈使句、指令句」及候选人回答，自动配对成问答组。
- **背景感知优化**：结合用户上传的简历 / 项目资料，生成贴合个人经历的高质量参考答案。
- **量化评分**：对原始回答从「要点覆盖（70分）+ 逻辑表达（30分）」两个维度打分，给出改进方向。
- **大文件直传**：支持客户端直传 OSS（预签名 URL / 分片上传），后端异步识别，避免超时。
- **异步任务 + SSE**：上传与分析全程异步执行，通过 Server-Sent Events 实时推送进度。

### 🧑‍💼 AI 模拟面试
- **真人语音对练**：AI 面试官出题，用户语音作答，全流程模拟真实面试节奏。
- **断点续答**：刷新页面可恢复进度——当前题目、历史答案、剩余时间一并还原。
- **逐题评分 + 参考答案**：每道题实时给出 AI 评分、点评与优化参考。
- **视频回放报告**：支持录制面试视频并上传 OSS，生成可回看的完整模拟面试报告。
- **TTS 语音合成**：基于火山引擎 Seed-TTS 2.0，让 AI 面试官「开口说话」，支持流式合成。

### 📄 智能简历评估
- **岗位自适应**：自动识别简历目标岗位类型（技术开发 / 产品 / 设计 / 运营商务 / 通用），匹配对应评估维度。
- **多维度打分**：从项目深度、量化结果、技术合理性、表达专业性等维度逐项评分。
- **优化建议**：以资深 HR 视角输出可落地的简历改写建议，并保存历史评估记录。

### 👤 用户与增长体系
- **手机号登录**：阿里云短信验证码登录 / 注册，密码登录，密码重置；手机号 AES-256-GCM 加密存储。
- **JWT 鉴权**：7 天有效期 Token。
- **签到 & 虚拟货币**：每日签到累计连续天数，发放「面豆 / 可可豆」等虚拟激励。
- **邀请裂变**：邀请码机制，邀请奖励配额。

### 💳 配额、会员与支付
- **精细化配额**：复盘 / 模拟面试 / 简历评估分别计量，区分 basic / premium 等级与有效期。
- **会员套餐**：月度 / 年度 / 终身会员，差异化的每日 / 每月用量与并发上限。
- **在线支付**：集成 ZPay（支付宝），完整的下单、回调、订单查询流程。
- **兑换码**：支持兑换码核销发放配额。
- **兜底退款**：扣减配额后流程中断时，定时任务自动退还（孤儿任务 10 分钟超时回滚）。

### 🗂️ 辅助功能
- **收藏夹**：收藏任意问答组，方便反复研读。
- **浏览历史**：自动记录复盘浏览记录。
- **用户反馈 & 问卷**：公开反馈墙、管理员回复、用户调研问卷。

---

## 🧩 产品形态

```
┌──────────────────────────────────────────────────────────────┐
│                        用户（求职者）                            │
└───────────────┬──────────────────┬───────────────────┬────────┘
                │                  │                   │
        🎧 面试复盘          🧑‍💼 模拟面试          📄 简历评估
                │                  │                   │
        ┌───────▼──────────────────▼───────────────────▼───────┐
        │                  FastAPI 后端服务                      │
        │   鉴权 · 配额 · 支付 · 任务编排 · SSE 进度推送          │
        └───────┬──────────────────┬───────────────────┬───────┘
                │                  │                   │
         火山 ASR/TTS         大模型 LLM            火山 OCR
         (语音↔文字)      (豆包/DeepSeek/千问)    (图片简历识别)
                │                  │                   │
        ┌───────▼──────────────────▼───────────────────▼───────┐
        │          MySQL（业务数据） + 阿里云 OSS（音视频）       │
        └────────────────────────────────────────────────────────┘
```

---

## 🖼 界面预览

> 📌 _截图与演示 GIF 待补充。把图片放入 `docs/screenshots/` 后，替换下方占位即可。_

| 面试复盘 | 模拟面试 | 简历评估 |
|:---:|:---:|:---:|
| _（待补充）_ | _（待补充）_ | _（待补充）_ |
| `docs/screenshots/review.png` | `docs/screenshots/mock.png` | `docs/screenshots/resume.png` |

<!--
图片就绪后，按如下方式替换上表占位单元格：
| <img src="docs/screenshots/review.png" width="260"> | <img src="docs/screenshots/mock.png" width="260"> | <img src="docs/screenshots/resume.png" width="260"> |
-->

---

## 🛠 技术架构

| 分层 | 技术选型 |
|------|----------|
| **Web 框架** | FastAPI + Uvicorn（异步、多 worker、32 线程池） |
| **数据库** | MySQL 8.0（PyMySQL，InnoDB / utf8mb4），启动时自动建表与迁移 |
| **鉴权** | JWT（python-jose，HS256），手机号 AES-256-GCM 加密 |
| **语音识别 ASR** | 火山引擎 Seed ASR（标准版 + 大模型极速版 Flash） |
| **语音合成 TTS** | 火山引擎 Seed-TTS 2.0（WebSocket 流式） |
| **大模型 LLM** | 豆包 Doubao · DeepSeek V3/V4 Flash · 通义千问 Qwen-Long（多模型路由 + 系统提示词前缀缓存） |
| **OCR** | 火山引擎 VisualService（图片简历识别） |
| **文档解析** | pdfplumber（PDF）、python-docx（Word） |
| **对象存储** | 阿里云 OSS（预签名直传、分片上传、传输加速） |
| **短信** | 阿里云短信服务（dypnsapi） |
| **支付** | ZPay（支付宝） |
| **前端** | 原生 HTML / CSS / JS（静态页面，由后端托管） |
| **部署** | Nginx 反向代理 + systemd 服务 + PowerShell 一键部署脚本 |

### 设计亮点
- **异步任务编排**：上传、识别、分析全链路异步化，`task_manager` 统一管理任务，SSE 实时推送状态。
- **配额事务安全**：`quota_service` 采用「先扣减、后执行、失败兜底退款」模式，`pending_ops` 表追踪中断操作，定时任务自动回滚。
- **多模型容错**：LLM 服务封装多家大模型，可按场景路由与降级。
- **提示词缓存**：固定系统提示词复用 API 前缀缓存，降低 token 成本与延迟。
- **自动化运维**：每日定时清理过期配额 / 会员，自动备份代码与数据库，支持一键回滚。

---

## 🚀 快速开始

### 环境要求
- Python **3.10+**
- MySQL **8.0+**
- 各云服务账号密钥（火山引擎、阿里云 OSS / 短信、ZPay 等）

### 1. 克隆项目
```bash
git clone git@github.com:skyBirdDeathJava/mianba.git
cd mianba/backend
```

### 2. 安装依赖
```bash
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 3. 配置环境变量
```bash
cp .env.example .env
# 编辑 .env，填入数据库、火山引擎、OSS、短信、支付等密钥
```

关键配置项（详见 `.env.example`）：

| 分类 | 变量 |
|------|------|
| 数据库 | `MYSQL_HOST` / `MYSQL_USER` / `MYSQL_PASSWORD` / `MYSQL_DATABASE` |
| 鉴权 | `JWT_SECRET_KEY` / `PHONE_ENCRYPTION_KEY` / `AUTHOR_PHONE` |
| 火山 ASR/OCR | `VOLCENGINE_APP_ID` / `VOLCENGINE_ACCESS_KEY` / `VOLCENGINE_SECRET_KEY` / `VOLCENGINE_VISUAL_AK` / `VOLCENGINE_VISUAL_SK` |
| 大模型 | `ARK_API_KEY`（豆包/DeepSeek）/ `DEEPSEEK_V4_API_KEY` / `DASHSCOPE_API_KEY`（千问） |
| 阿里云 OSS | `OSS_ACCESS_KEY_ID` / `OSS_ACCESS_KEY_SECRET` / `OSS_BUCKET` / `OSS_ENDPOINT` |
| 阿里云短信 | `ALIYUN_ACCESS_KEY_ID` / `ALIYUN_ACCESS_KEY_SECRET` / `ALIYUN_SMS_SIGN_NAME` / `ALIYUN_SMS_TEMPLATE_CODE` |
| 支付 | `ZPAY_PID` / `ZPAY_KEY` / `ZPAY_NOTIFY_URL` / `ZPAY_RETURN_URL` |

> 💡 首次启动会自动创建全部数据表并初始化商品 / 会员套餐，无需手动建表。

### 4. 启动服务
```bash
# 开发模式（单进程）
python start_simple.py

# 生产模式（4 worker，自动监听 8023）
python main.py
```

服务默认运行在 **`http://localhost:8023`**：
- 首页：`http://localhost:8023/`
- 健康检查：`http://localhost:8023/health`
- 静态页面：`/static/*.html`

---

## 📡 API 概览

所有接口以 `/api` 为前缀，鉴权接口需在 Header 携带 `Authorization: Bearer <token>`。

| 模块 | 路由前缀 | 说明 |
|------|----------|------|
| 认证 | `/api/register` `/api/login` `/api/send_code` `/api/login_by_phone` | 注册、登录、短信验证码、密码重置 |
| 用户 | `/api/user/info` `/api/user/quotas` `/api/upload_background` `/api/user/invite_info` | 用户信息、配额、背景资料、邀请 |
| 复盘 | `/api/upload_and_recognize` `/api/analyze` `/api/analyze_async` `/api/interview/list` | 上传识别、分析、异步分析、记录列表 |
| 模拟面试 | `/api/mock/create` `/api/mock/answer` `/api/mock/result/{id}` `/api/mock/reports` | 创建会话、答题、结果、报告 |
| 简历评估 | `/api/resume-analyzer/analyze` `/api/resume-analyzer/history` | 上传分析、历史记录 |
| 语音合成 | `/api/tts` `/api/tts/stream` | TTS 合成 / 流式合成 |
| 支付 | `/api/create_order` `/api/order/{id}` `/api/orders` | 下单、订单查询、订单列表 |
| 兑换 | `/api/exchange/analysis` `/api/exchange/mock` `/api/exchange/resume_eval` | 兑换码核销 |
| 签到 | `/api/sign/status` `/api/sign/in` | 签到状态、签到 |
| 收藏/历史 | `/api/favorite/*` `/api/history/*` | 收藏、浏览历史 |
| 反馈/问卷 | `/api/feedback/*` `/api/quiz/*` | 反馈、调研问卷 |
| 进度推送 | `/api/task/stream/{task_id}` | SSE 任务进度流 |

---

## 🌐 部署上线

项目提供完整的生产部署工具链：

### 一键部署（Windows / PowerShell）
```powershell
.\deploy.ps1
```
脚本自动完成：SSH 连通性检查 → 备份服务器 `.env` → rsync/scp 同步代码 → 还原 `.env` → 安装依赖 → 重启 systemd 服务 → 校验端口与状态。

### 运维脚本（`baotools/`）
| 脚本 | 用途 |
|------|------|
| `nginx_mianbar.conf` | Nginx 反代配置（HTTPS、大文件上传、超时调优） |
| `fix_nginx_timeout.sh` | 修复 Nginx 上传超时 |
| `auto-backup.sh` | 每日自动备份代码（保留 7 天） |
| `restore-db.sh` | 数据库快速恢复（本地 / OSS 备份） |
| `rollback-mianbar.sh` | 代码一键回滚 |

### 生产架构
```
用户 → Nginx (443/HTTPS) → 反向代理 → Uvicorn (127.0.0.1:8023, 4 workers)
                                              ├── MySQL
                                              └── 阿里云 OSS / 火山引擎 / ZPay
```

---

## 📁 目录结构

```
mianba/
├── backend/                    # 后端服务
│   ├── main.py                 # 应用入口（路由注册、启动任务、定时清理）
│   ├── start_simple.py         # 开发模式启动
│   ├── config.py               # 全局配置（密钥、模型、会员规则）
│   ├── database.py             # MySQL 连接与建表 / 迁移
│   ├── models.py               # Pydantic 请求模型
│   ├── auth.py                 # JWT 鉴权依赖
│   ├── requirements.txt        # Python 依赖
│   ├── .env.example            # 环境变量模板
│   ├── routers/                # 路由层（按业务拆分）
│   │   ├── interview.py        #   面试复盘
│   │   ├── mock.py             #   模拟面试
│   │   ├── resume_analyzer.py  #   简历评估
│   │   ├── auth.py / user.py   #   认证 / 用户
│   │   ├── payment.py          #   支付订单
│   │   ├── tts.py              #   语音合成
│   │   └── ...                 #   签到/收藏/历史/反馈/问卷/兑换/SSE
│   ├── services/               # 业务逻辑层
│   │   ├── llm_service.py      #   大模型调用与路由
│   │   ├── asr_worker.py       #   ASR 识别
│   │   ├── quota_service.py    #   配额事务与退款兜底
│   │   ├── mock_service.py     #   模拟面试逻辑
│   │   ├── mock_report_service.py  # 模拟面试报告
│   │   ├── payment_service.py  #   支付
│   │   ├── tos_service.py      #   对象存储
│   │   ├── sms_auth_service.py #   短信验证
│   │   ├── task_manager.py     #   异步任务管理
│   │   └── ...
│   ├── utils/                  # 工具（加密、JSON 解析等）
│   └── static/                 # 前端静态页面与资源
├── baotools/                   # 运维脚本（部署 / 备份 / 回滚 / Nginx）
├── deploy.ps1                  # 一键部署脚本
└── README.md
```

---

## 🤝 贡献

欢迎提交 Issue 与 Pull Request。提交前请确保：
- 代码风格与现有模块保持一致；
- 涉及数据库变更时，在 `database.py` 中以幂等方式补充迁移语句；
- 不提交任何密钥（`.env` 已被忽略）。

---

<div align="center">

**面吧 Mianba** — 让每一次面试，都成为可复盘、可优化、可成长的经验。

</div>
