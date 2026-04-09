# 面霸 — 技术方案

## 1. 技术栈选择

### 1.1 后端

| 技术 | 说明 |
|------|------|
| Python + FastAPI | AI 生态好，开发快，异步支持好 |
| python-dotenv | 环境变量管理 |
| requests | HTTP 请求，调用火山引擎 API |
| python-multipart | 文件上传支持 |
| tos | 火山引擎 TOS SDK，对象存储 |

### 1.2 第三方服务

| 服务 | 说明 |
|------|------|
| 火山引擎 ASR（标准版） | 录音文件识别，支持说话人区分 |
| 火山引擎 TOS | 对象存储，存音频文件 |
| 火山豆包 / 通义千问 | LLM 大模型，生成优化回答 |

### 1.3 前端

| 技术 | 说明 |
|------|------|
| 简单 HTML + CSS + JS | MVP 阶段，托管在后端服务上 |

### 1.4 后续阶段技术选型（Phase 2+）

| 技术 | 说明 |
|------|------|
| PostgreSQL | 用户、历史记录存储 |
| ChromaDB | 简历/项目文档向量检索 |
| JWT | 用户认证 |
| 微信支付 SDK | 支付接入 |

## 2. 架构设计

### 2.1 系统架构

```mermaid
graph TD
  A[前端 HTML 页面] -->|托管在| B[FastAPI 后端服务]
  B -->|上传音频| C[火山引擎 TOS]
  B -->|提交识别任务| D[火山引擎 ASR]
  D -->|轮询结果| B
  B -->|生成优化回答| E[LLM 豆包/通义千问]
  E -->|返回优化结果| B
  B -->|返回完整结果| A
```

### 2.2 核心流程

1. **音频上传流程**：
   - 前端接收用户上传的音频文件
   - 前端将文件通过 HTTP POST 请求发送到后端
   - 后端接收文件并保存到临时目录
   - 后端将文件上传到火山引擎 TOS
   - 后端返回 TOS 签名 URL

2. **语音识别流程**：
   - 后端使用 TOS 签名 URL 调用火山引擎 ASR 标准版 API
   - 后端提交识别任务，启用说话人区分
   - 后端轮询识别结果（最长 3 分钟）
   - 识别完成后，后端解析说话人信息

3. **问答对提取流程**：
   - 后端从识别结果中提取说话人信息
   - 后端根据说话人 ID 区分面试官和用户
   - 后端将连续的同一说话人文本合并
   - 后端生成结构化的问答对列表

4. **AI 优化流程**：
   - 后端将问答对 + 用户背景信息组装 Prompt
   - 后端调用 LLM API 生成优化回答
   - 后端解析 LLM 返回的优化结果
   - 后端返回原始回答 vs 优化回答的对比

## 3. 目录结构

```
├── backend/                 # 后端应用
│   ├── src/
│   │   ├── app.py          # FastAPI 应用入口
│   │   └── routes/         # 路由模块
│   │       ├── __init__.py
│   │       ├── recognize.py # 识别相关路由
│   │       └── upload.py   # 上传相关路由
│   ├── temp/               # 临时文件存储
│   ├── index.html          # 前端页面（托管在后端）
│   ├── .env                # 环境变量
│   ├── .env.example        # 环境变量示例
│   └── requirements.txt    # Python 依赖
├── plan.md                 # 项目排期计划
├── requirements.md         # 产品需求文档
├── solution.md             # 技术方案
└── README.md               # 项目说明
```

## 4. 后端实现

### 4.1 核心模块

1. **文件上传模块**：
   - 接收前端上传的文件
   - 验证文件格式（MP3/MP4/M4A）
   - 保存到临时目录
   - 上传到火山引擎 TOS
   - 生成签名 URL

2. **语音识别模块**：
   - 调用火山引擎 ASR 标准版 API
   - 提交识别任务（submit）
   - 轮询识别结果（query）
   - 解析说话人信息
   - 超时处理（最长 3 分钟）

3. **问答对提取模块**：
   - 从识别结果中提取说话人信息
   - 区分面试官问题 vs 用户回答
   - 生成结构化问答对

4. **AI 优化模块**：
   - 组装 Prompt（问答对 + 用户背景）
   - 调用 LLM API
   - 解析优化结果
   - 返回对比数据

### 4.2 API 端点设计

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | / | 返回前端页面 |
| GET | /health | 健康检查 |
| POST | /api/upload_and_recognize | 上传音频并识别（一步到位） |
| POST | /api/upload | 上传音频文件 |
| GET | /api/recognize | 调用语音识别 |
| POST | /api/extract_qa | 提取问答对 |
| POST | /api/optimize | AI 优化回答 |

### 4.3 火山引擎 ASR API 调用

1. **认证方式**：
   - 使用 APP_ID + ACCESS_KEY 进行认证
   - 请求头携带 X-Api-App-Key、X-Api-Access-Key

2. **任务提交（submit）**：
   - 端点：`https://openspeech.bytedance.com/api/v3/auc/bigmodel/submit`
   - 传入音频 URL（TOS 签名 URL）
   - 启用说话人区分（enable_speaker_info: True）
   - 返回 task_id 和 X-Tt-Logid

3. **结果查询（query）**：
   - 端点：`https://openspeech.bytedance.com/api/v3/auc/bigmodel/query`
   - 使用 task_id 和 X-Tt-Logid 查询
   - 状态码 20000001 表示处理中
   - 状态码 20000000 表示完成
   - 轮询间隔 3 秒，最大重试 60 次

4. **结果解析**：
   - 提取 utterances 数组
   - 每个 utterance 包含 speaker_id 和 text
   - 按 speaker_id 分组，区分面试官和用户

### 4.4 TOS 对象存储

1. **上传流程**：
   - 使用 TOS SDK 创建 TosClientV2
   - 调用 put_object_from_file 上传文件
   - 生成预签名 URL（有效期 1 小时）

2. **文件命名规则**：
   - 格式：`audio/{日期}/{时间}_{用户ID}_{文件名}{扩展名}`
   - 示例：`audio/20260409/143052_a1b2c3d4_面试录音.mp3`

### 4.5 LLM 调用（待实现）

1. **Prompt 设计**：
   - 输入：问答对 + 用户背景信息
   - 输出：优化后的回答
   - 要求：结合用户项目经历，给出具体、有深度的优化建议

2. **调用方式**：
   - 调用火山豆包或通义千问 API
   - 逐个问题优化，避免一次性处理导致质量下降
   - 设置合理的 temperature 和 max_tokens

## 5. 前端实现

### 5.1 页面结构

当前 MVP 阶段使用简单 HTML 页面，托管在后端服务上：

1. **上传区域**：
   - 文件选择按钮
   - 支持格式提示（MP3/MP4/M4A）
   - 上传并识别按钮

2. **状态显示区域**：
   - 处理状态文本
   - 日志区域

3. **结果展示区域**：
   - 识别结果文本框
   - 复制按钮

### 5.2 后续页面设计（Phase 2+）

1. **问答对展示**：
   - 面试官问题与用户回答分栏展示
   - 支持手动修正说话人标识
   - 支持编辑问答对内容

2. **AI 优化对比**：
   - 原始回答 vs 优化回答左右对比
   - 高亮差异部分
   - 一键复制优化回答

3. **背景资料上传**：
   - 简历/项目文档上传区域
   - 文档预览

4. **历史记录**：
   - 面试列表
   - 详情页
   - 搜索和筛选

## 6. 环境变量

后端需要配置以下环境变量：

```env
# 火山引擎 ASR
VOLCENGINE_APP_ID=你的APP_ID
VOLCENGINE_ACCESS_KEY=你的ACCESS_KEY
VOLCENGINE_SECRET_KEY=你的SECRET_KEY

# 火山引擎 TOS
VOLCENGINE_TOS_AK=你的TOS_AK
VOLCENGINE_TOS_SK=你的TOS_SK
VOLCENGINE_TOS_BUCKET=interview-audio-2026
VOLCENGINE_TOS_ENDPOINT=https://tos-cn-beijing.volces.com
VOLCENGINE_TOS_REGION=cn-beijing

# 服务配置
PORT=8001
```

## 7. 部署方案

### 7.1 本地开发

```bash
# 安装依赖
cd backend
pip install -r requirements.txt

# 配置环境变量
cp .env.example .env
# 编辑 .env 填入实际密钥

# 启动服务
python src/app.py
```

### 7.2 生产部署

- 后端：部署到云服务器，配置环境变量
- 前端：托管在后端服务上，无需单独部署
- TOS：配置 CORS 和访问权限
- 域名：配置 HTTPS 证书

## 8. 性能优化

1. **文件上传优化**：
   - 限制文件大小（≤100MB）
   - 使用 TOS 分块上传（大文件）
   - 显示上传进度

2. **API 调用优化**：
   - 合理设置轮询间隔（3 秒）
   - 设置超时时间（3 分钟）
   - 异步处理，避免阻塞

3. **LLM 调用优化**：
   - 逐个问题优化，避免超时
   - 缓存常见问题的优化结果
   - 流式返回（SSE），提升用户体验

## 9. 安全考虑

1. **文件验证**：
   - 验证文件格式（MP3/MP4/M4A）
   - 限制文件大小（≤100MB）
   - 防止路径遍历攻击

2. **API 安全**：
   - 保护火山引擎 API 密钥（环境变量存储）
   - 实现请求速率限制
   - 不在前端暴露 API 密钥

3. **数据安全**：
   - 临时文件定期清理
   - 不在日志中记录敏感信息
   - TOS 签名 URL 设置有效期（1 小时）

4. **用户认证（Phase 2）**：
   - JWT Token 认证
   - 密码加密存储
   - Token 刷新机制

## 10. 监控与运维

1. **日志**：
   - 记录 API 调用状态和耗时
   - 记录错误信息和堆栈
   - 记录用户操作行为

2. **监控**：
   - 服务健康检查（/health）
   - API 调用成功率
   - 识别耗时统计

3. **告警**：
   - 服务异常告警
   - API 调用失败告警
   - 存储空间告警
