# AI 模拟面试（个人知识库 RAG + AI 出题 + 追问）— 实现方案

> 状态：设计稿（待评审）  
> 适用分支：基于 `main`  
> 涉及目录：`backend/`

> **产品定位**：本功能是一个**独立的端到端模块**——「**AI 模拟面试**」，由四部分合成一条完整体验：
> **① 个人知识库（RAG）→ ② AI 面试官出题 → ③ 逐题作答 + 动态追问 → ④ 评分报告**。
> 它在产品上作为**独立入口**出现（独立页面 / 导航项），与现有「面试复盘」「（基于复盘记录的）模拟面试」并列。
> 工程上**复用** `mock_sessions` 生命周期与评分/报告链路，但对外是一个自成一体的功能。
>
> **另外**：其中的「**③ 追问**」能力是通用的，需**同时回填到现有的「基于复盘记录的模拟面试」**（`/api/mock/create`）中——即两种模拟面试都支持追问。详见 §9。

---

## 1. 背景与目标

### 1.1 现状
当前的「模拟面试」**并不会出题**——它只是把用户已有面试录音里抽取出来的问答（`interview_records.qa_pairs`）拿来重练：

- `routers/mock.py` 的 `POST /api/mock/create` 读取某条 `interview_records` / `mock_interview_reports`，把其中的 `question.text` 当题目、`optimized_answer` 当参考答案，写入一个 `mock_sessions` 行。
- 之后 `start → next_question → answer / finish_with_audios → report` 是一套**通用的作答/评分/报告流程**，与「题目从哪来」无关。

### 1.2 目标
新增一个**独立的端到端功能「AI 模拟面试」**，由四段组成：

1. **个人知识库（RAG）**：用户上传文档（简历 / 项目 / 笔记等），系统抽取文本、切块、向量化入库。
2. **AI 面试官出题**：结合 **个人知识库 + 目标岗位 / JD / 难度**，由大模型**主动生成一批面试题**（含参考答案）。
3. **逐题作答 + 动态追问**：用户逐题作答；AI 顺着真实回答**动态生成追问题**深挖（§9）。
4. **评分报告**：作答（含追问）一并进入评分与报告。

并且——**追问（第 3 段）是通用能力，需同时回填到现有「基于复盘记录的模拟面试」**（`/api/mock/create`），使两种模拟面试都支持追问。

### 1.3 已确认的产品决策
| 决策项 | 结论 |
|--------|------|
| 出题依据 | **知识库 + 岗位/JD/难度** 两者结合 |
| 知识库形态 | **RAG 向量检索**（语义检索，非全文拼接） |
| 交互方式 | **一次性出 N 题**，逐题作答 → 评分报告（复用现有 mock 流程） |
| 计费 | **暂不计费**，登录即可用 |

### 1.4 预期结果
- 新增一个独立功能「**AI 模拟面试**」，含三条链路：**知识库管理** + **AI 出题** + **动态追问**。
- 作答 → 评分 → 报告**完全复用**现有 `mock.py` / `mock_service.py` / `mock_report_service.py`。
- **追问能力同时回填**到现有「基于复盘记录的模拟面试」（`/api/mock/create`），两种入口共用同一套追问逻辑。
- 产品上以**独立页面/入口**呈现（建议新增 `static/ai_interview.html`），不与现有 `mock_interview.html` 混在一起。

---

## 2. 架构决策

### 2.1 向量存储：MySQL JSON + Python 暴力余弦
- **方案**：chunk 的 embedding 以 `JSON` 列存进 MySQL；检索时把该用户的全部 chunk 向量取出，在 Python 内用 numpy 做暴力余弦相似度排序。
- **理由**：
  - 单用户知识库很小（几篇文档 → 几十~几百 chunk），暴力检索亚毫秒级、结果精确。
  - **零新增基础设施**（不引入 Milvus / pgvector / Redis），与项目「结构化数据存 MySQL JSON」的既有风格一致。
  - **前向兼容**：`kb_chunks` 把向量单列隔离，所有检索只走 `retrieve_relevant_chunks()` 一个函数；将来换真正的 ANN 索引只需重写该函数，**不动表结构、不动调用方**。

### 2.2 Embedding 模型：DashScope 默认 / Ark 备选
- **默认**：DashScope `text-embedding-v3`，复用已初始化的 `qwen_client`（`OpenAI(base_url=DASHSCOPE_BASE_URL)`，OpenAI 兼容）。支持 `dimensions` 参数（默认 1024），**单次最多 10 条输入**，需分批。
- **备选**：Ark `doubao-embedding`，复用 `ark_client`，调用形态相同。
- **统一调用形态**：`resp = client.embeddings.create(model=MODEL, input=[...]); vecs = [d.embedding for d in resp.data]`。
- ⚠️ **最大风险点**：embedding 模型 id 必须对照账号已开通模型确认。模型 id 与 provider 开关放 `config.py`，做成一行可改。

### 2.3 出题模型：复用 DeepSeek V4 Flash
- 复用 `services/llm_service.py` 的 `call_deepseek_v4_flash(prompt, system_prompt)`（async、JSON 模式、自带 Ark 兜底），**不新增 client**。

### 2.4 异步出题 + SSE 进度
- 出题慢（RAG 检索 + LLM 生成），复用 `routers/interview.py` 的既有模式：
  - 端点 `create_task()` → 立即返回 `task_id`；
  - `asyncio.create_task(_background_generate_ai(...))` 后台跑；
  - 通过 `services/task_manager.py` 的 `publish_progress()` 推送；
  - 前端走现成的 `GET /api/task/stream/{task_id}`（`routers/events.py`）。
- ⚠️ **遗留限制**：`main.py` 用 `uvicorn ... workers=4` 多进程，`task_manager` 是**进程内内存**，SSE 跨 worker 会断；`start_simple.py` 单进程可用。此问题 `interview.py` 已存在，本功能继承，**不在此修复**。

---

## 3. 数据库设计

在 `backend/database.py` 的 `init_db()` 中、表 23（`resume_evaluation_records` / `site_config`）之后、最终 `conn.commit()` 前新增两张表。`CREATE TABLE IF NOT EXISTS` 幂等，**无需 ALTER 迁移**。风格沿用现有（InnoDB / utf8mb4 / `created_at DATETIME NOT NULL` / 索引）。

### 3.1 `kb_documents`（知识库文档）
| 字段 | 类型 | 说明 |
|------|------|------|
| id | INT PK AUTO_INCREMENT | |
| doc_id | VARCHAR(255) UNIQUE | uuid |
| user_id | VARCHAR(255) | 所属用户 |
| title | VARCHAR(255) | 文档标题（默认取文件名） |
| original_filename | VARCHAR(255) | 原始文件名 |
| file_type | VARCHAR(50) | 扩展名 |
| tos_url | TEXT | OSS 对象（可选） |
| text_length | INT | 提取文本长度 |
| chunk_count | INT | 分块数 |
| status | VARCHAR(50) | `processing` / `ready` / `failed` |
| error_message | TEXT | 失败原因 |
| created_at / updated_at | DATETIME | |

索引：`doc_id`、`user_id`、`status`。

### 3.2 `kb_chunks`（分块 + 向量）
| 字段 | 类型 | 说明 |
|------|------|------|
| id | INT PK AUTO_INCREMENT | |
| chunk_id | VARCHAR(255) UNIQUE | uuid |
| doc_id | VARCHAR(255) | 所属文档 |
| user_id | VARCHAR(255) | 冗余，便于按用户取全部块 |
| chunk_index | INT | 块序号 |
| content | TEXT | 块文本 |
| embedding | JSON | `list[float]`，~1024 维 ≈ 10–15 KB |
| embed_model | VARCHAR(100) | 产出该向量的模型（便于安全重嵌） |
| created_at | DATETIME | |

索引：`doc_id`、`user_id`。

> JSON 体积：1024 维 ≈ 10–15 KB / 向量，单用户数百条远低于 `max_allowed_packet`（默认 4MB），无压力。

---

## 4. 后端实现

### 4.1 `config.py`（新增 embedding 配置）
```python
# Embedding（默认 DashScope text-embedding-v3，备选 Ark doubao-embedding）
EMBEDDING_PROVIDER = os.getenv("EMBEDDING_PROVIDER", "dashscope")  # dashscope | ark
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "text-embedding-v3")
EMBEDDING_DIM = int(os.getenv("EMBEDDING_DIM", 1024))
```

### 4.2 新增 `services/embedding_service.py`
复用 `llm_service` 的 `qwen_client` / `ark_client`；新增 `numpy`。

| 函数 | 签名 | 说明 |
|------|------|------|
| `embed_texts` | `(texts: list[str]) -> list[list[float]]` | 批量嵌入；DashScope 每批 10 条；顺序保持 |
| `embed_query` | `(query: str) -> list[float]` | `embed_texts([query])[0]` |
| `chunk_text` | `(text, chunk_size=600, overlap=120) -> list[str]` | KB 专用小分块：先按 `\n` 切再打包 + 重叠；跳过空白块。**区别于** `llm_service.split_dialogue_chunks`(8000/3000) |
| `cosine_similarity` | `(a, b) -> float` | numpy 实现，防零向量 |
| `retrieve_relevant_chunks` | `(user_id, query, top_k=6) -> list[dict]` | RAG 核心，见下 |

`retrieve_relevant_chunks` 实现要点：
1. `qvec = embed_query(query)`；
2. `get_all(conn, "kb_chunks", condition_expr="user_id = %s", condition_values=[user_id])`；
3. 对每行 `json.loads(row["embedding"])`，堆成 numpy 矩阵；
4. 向量化余弦，`argsort` 取 top_k；
5. 返回 `[{chunk_id, doc_id, content, score}]`（score 降序）；无数据返回 `[]`。

### 4.3 新增 `services/kb_service.py`
复用 `background_service.extract_text_from_resume`、`embedding_service`、`db_operations`。

| 函数 | 签名 | 说明 |
|------|------|------|
| `ingest_document` | `(user_id, file_path, file_ext, filename, title=None, tos_url="") -> doc_id` | 见下流程 |
| `list_documents` | `(user_id) -> list[dict]` | 按 `created_at` 倒序；不返回向量重字段 |
| `delete_document` | `(user_id, doc_id) -> bool` | 先校验 owner，再删 `kb_chunks` 再删 `kb_documents` |
| `get_kb_context` | `(user_id, query, top_k=6, max_chars=4000) -> str` | 调检索，拼接 top chunk 文本并截断；KB 空返回 `''`（优雅降级） |

`ingest_document` 流程：
1. `doc_id = uuid`，插 `kb_documents`（`status='processing'`）；
2. `text = extract_text_from_resume(file_path, file_ext)`（复用）；
3. `chunks = chunk_text(text)`；
4. `vectors = embed_texts(chunks)`（批量）；
5. 批量插 `kb_chunks`（`chunk_id, doc_id, user_id, chunk_index, content, embedding, embed_model`）；
6. 更新 `kb_documents`：`status='ready'`、`text_length`、`chunk_count`；
7. 任意异常 → 置 `status='failed'` + `error_message`，并 re-raise。

### 4.4 新增 `routers/kb.py`
镜像 `routers/user.py` 的 `upload_background` 结构；复用 `get_current_user`、`config.TEMP_DIR`、`tos_service.upload_to_oss`。在 `main.py` 注册。

| 端点 | 说明 |
|------|------|
| `POST /api/kb/upload` | multipart `file` + 可选 `title`；允许 `.txt/.docx/.pdf/.jpg/.jpeg/.png`。存临时文件 → 可选传 OSS → 在 executor 跑 `ingest_document` → `finally` 删临时文件 → 返回 `{success, doc_id, chunk_count}`。**无配额扣减**。v1 同步处理（文档少够快），后续大文件可切 `create_task` |
| `GET /api/kb/list` | `{success, documents:[...]}` |
| `DELETE /api/kb/{doc_id}` | `{success}` |

### 4.5 新增 `services/ai_interview_service.py`（出题逻辑）
复用 `call_deepseek_v4_flash`、`utils.helpers.extract_json_from_text` / `safe_json_loads`。

- `AI_INTERVIEW_SYSTEM_PROMPT`：仅输出 JSON；每题输出 `question`、`reference_answer`、`focus`；难度 `basic/intermediate/advanced` 决定深度；**优先围绕知识库真实经历出题，JD 定方向与必考点**。
- **承重细节（关键）**：`reference_answer` **必须**用 `【参考回答】\n...` 标记包裹（可加 `【回答思路】`）。已核实 `services/mock_report_service.py` 的 `batch_evaluate_answers`（约 L130–188）按 `【参考回答】` 切分解析参考答案——只有带标记，报告半程才能**原样复用**。
- `generate_interview_questions(kb_context, position, jd_text, level, num_questions=6) -> list[{question, reference_answer, focus}]`：拼 user prompt → 调 LLM → `safe_json_loads(extract_json_from_text(...))` → 防御性裁剪到 `num_questions`、丢弃缺字段项。
- RAG 检索 query：`f"{position} {jd_text} {level}"`。

### 4.6 `routers/mock.py`：新增 AI 出题创建端点
**决策：加 `POST /api/mock/create_ai` 到现有 `mock.py`，不另建 router。**  
理由：下游全生命周期（`start/next_question/answer/finish_with_audios/result/reports/report/resume`）都在 `mock.py` 且都操作 `mock_sessions` 行；出题只是换一种方式填充该行，同文件可直接 import `create_mock_session`。另建 router 只会重复 import 同一批 mock 辅助函数、割裂流程。

请求体：
```python
class CreateAIRequest(BaseModel):
    position: str
    jd_text: str = ""
    level: str = "intermediate"   # basic | intermediate | advanced
    num_questions: int = 6
```

端点逻辑：
1. `task_id = create_task()`，`publish_progress(task_id, 5, "正在检索知识库...")`，`asyncio.create_task(_background_generate_ai(...))`，返回 `{success, task_id}`。
2. `_background_generate_ai`：
   - executor 跑 `get_kb_context(user_id, f"{position} {jd_text} {level}")`（阻塞 DB + embedding）→ `publish_progress(20)`；
   - `await generate_interview_questions(...)` → `publish_progress(45)`；空结果则 `publish_progress(0, error=...)` 返回；
   - `questions = [it["question"]]`、`optimized_answers = [it["reference_answer"]]`；
   - executor 跑 `create_mock_session(user_id, "", questions, optimized_answers, 0, title=position, ...)`；
   - `publish_progress(100, result={session_id, total_questions, questions})`。

### 4.7 需改动的现有代码（三处，均为加 guard / 可选 kwarg，非重写）

**(a) `services/mock_service.py` `create_mock_session`**  
现签名 `(user_id, record_id, questions, optimized_answers=None, max_duration=0)`，且硬编码 `title="模拟面试"`。  
→ 扩展为可选 `title=None, position=None, level=None` + 追问参数 `enable_followup=True, max_followups=2, followup_depth=1`（默认值向后兼容）。除写列外，**统一**在此初始化 `config`（含追问开关）与 `question_meta`（按 `questions` 长度生成全 `base` 项）。这样**任何**入口创建的 session 都天然带追问元数据（见 §9.5c）。

**(b) `routers/mock.py` `finish_with_audios`**  
现会 `get_interview_record(session["record_id"])`，AI session 无 interview record。  
→ 加 guard：`record_id` 为空 / `"ai"` 时跳过该查询，标题取 `session["title"]`。  
`create_mock_report` / `get_previous_session` 以空 `record_id` 查询自然为 no-op（"上一次对比" 退化为无，报告仍按 `user_id` 正常保存/列出）。

**(c) `routers/mock.py` `/api/mock/create`（现有记录入口）+ `/api/mock/answer`**  
→ `create` 的请求参数新增可选 `enable_followup=True`（及 `max_followups`/`followup_depth`），透传给 `create_mock_session`——**这是把追问回填到原有模拟面试的落点**。  
→ `answer` 扩展为评分后按 `config` 生成并插入追问（两种入口共用，见 §9.5b）。

### 4.8 `requirements.txt`
新增 `numpy`（当前仅经 `onnxruntime` 间接引入，显式 pin）。

### 4.9 `main.py`
```python
from routers import auth, user, interview, ..., resume_analyzer, kb
...
app.include_router(kb.router)
```
catch-all `/{page}.html` 已能服务任意 `static/*.html`，无需额外页面路由。

---

## 5. 前端接入（仅 API 流，不含样式）

### 5.1 知识库管理
`static/profile.html` 加一块（或新建 `static/knowledge_base.html`）：
- `POST /api/kb/upload`（multipart，字段 `file`，可选 `title`）
- `GET /api/kb/list`
- `DELETE /api/kb/{doc_id}`

可直接复用 profile 里已有的 `upload_background` fetch 代码。

### 5.2 AI 模拟面试入口（独立页面）
**新建 `static/ai_interview.html`** 作为该功能的独立入口（不与现有 `mock_interview.html` 混用），并在导航/首页加独立入口卡片：
1. 表单：岗位、JD、难度（basic/intermediate/advanced）、题数、是否开启追问；
2. `POST /api/mock/create_ai` → 得 `task_id`；
3. `new EventSource('/api/task/stream/' + task_id)`，显示进度，终态读 `result.session_id`（**首个前端 SSE 消费点**，参考面试分析页的事件解析代码）；
4. 拿到 `session_id` 后复用作答/报告流程：`start → next_question → 作答（含追问，见 §9.7）→ 报告`。

### 5.3 追问回填到现有页面
现有 `static/mock_interview.html` 的逐题作答处按 §9.7 同步改造（消费 `answer` 返回的 `followups`/`total_questions`），使旧入口也支持追问。两页追问 JS 可共用。

---

## 6. 关键文件清单

| 文件 | 改动 |
|------|------|
| `backend/database.py` | 新增 `kb_documents`、`kb_chunks` |
| `backend/config.py` | 新增 embedding 配置 |
| `backend/services/embedding_service.py` | 新建：embed / chunk / retrieve / cosine |
| `backend/services/kb_service.py` | 新建：ingest / list / delete / get_kb_context（复用 `extract_text_from_resume`） |
| `backend/services/ai_interview_service.py` | 新建：`generate_interview_questions` + `generate_followup_questions` + prompts（复用 `call_deepseek_v4_flash`） |
| `backend/routers/kb.py` | 新建：上传 / 列表 / 删除 |
| `backend/routers/mock.py` | 加 `/api/mock/create_ai`；`finish_with_audios` 加 guard；`/api/mock/create` 加追问参数；`/api/mock/answer` 加追问生成 |
| `backend/services/mock_service.py` | `create_mock_session` 加可选 `title/position/level` + 追问参数，统一初始化 `config`/`question_meta` |
| `backend/main.py` | 注册 `kb.router` |
| `backend/requirements.txt` | 加 `numpy` |
| `backend/static/ai_interview.html` | **新建**：AI 模拟面试独立页面（出题 + 作答 + 追问） |
| `backend/static/profile.html` | 知识库管理 UI |
| `backend/static/mock_interview.html` | 现有模拟面试页：作答处加追问消费（回填） |

---

## 7. 验证（本地）

环境：端口 8023，`python start_simple.py`（单进程，SSE 可靠）；需 MySQL + `ARK_API_KEY` / `DASHSCOPE_API_KEY`；`pip install numpy`。

1. **启动/建表**：启动日志 `[OK] Database initialized`；`SHOW TABLES LIKE 'kb_%';` 应有 `kb_chunks`、`kb_documents`。
2. **登录**：走现有登录拿 Bearer token。
3. **入库**：`POST /api/kb/upload` 传小 `.txt`/`.docx` → `{success, doc_id, chunk_count>0}`；查 `kb_documents.status=ready`、`kb_chunks` 行数、`embedding` JSON 非空。
4. **检索（单测）**：REPL `retrieve_relevant_chunks(user_id, "后端工程师 Redis 缓存", top_k=3)` → 按 score 降序、语义相关块靠前。
5. **出题**：`POST /api/mock/create_ai {position, jd_text, level, num_questions}` → 得 `task_id`；`curl -N http://localhost:8023/api/task/stream/{task_id}` 看进度到 `completed` 带 `result.session_id` 与 N 题。
6. **作答+报告（复用）**：`start` → 循环 `next_question` → `POST /api/mock/answer`（豆包单题评分）或 `finish_with_audios` 传 dummy webm（DeepSeek 批量报告）→ 得 `report_id`；`GET /api/mock/report/{report_id}` 渲染 qa_pairs 含分数与 `optimized_answer`（证明 `【参考回答】` 标记贯通 `batch_evaluate_answers`）。
7. **列表/删除**：`GET /api/kb/list` 显示文档；`DELETE /api/kb/{doc_id}` 同时删 doc + chunks。

---

## 8. 风险

| 风险 | 等级 | 应对 |
|------|------|------|
| Embedding 模型 id / provider 不匹配账号 | 高（最易踩坑） | 放 `config.py`，上线前核对账号已开通模型 |
| Embedding API 延迟 | 中 | ingest 每 ≤10 chunk 一次批量、出题一次 query embed，可接受；PDF/OCR 慢则把 ingest 切到 `create_task` |
| SSE 多进程失效 | 中 | 仅 `start_simple.py` 单进程可靠（`interview.py` 既有遗留问题，本期不修） |
| MySQL JSON 体积 | 低 | 1024 维 ≈ 10–15 KB / 向量，单用户数百条无压力 |

---

## 9. 追问功能（Follow-up Questions）— 增量设计

### 9.1 现状（已核实）
代码库中**不存在任何追问逻辑**。`home.html` / `mock_interview.html` / `profile.html` 等出现的「AI面试官逐题追问」均为**营销文案**，后端 `mock` 流程只是把预设题目按 `current_index` 逐条发出，**不会根据用户回答动态生成深挖题**。本节为新增能力。

### 9.2 目标与适用范围
由一道**基础题**出发，在用户作答后，AI 顺着回答**动态生成若干道追问题**（深挖含糊点 / 薄弱点 / 亮点），插入到本场面试中继续作答，最终一并计入评分报告。

**适用范围（关键）：追问是通用能力，对两种模拟面试入口都生效：**
1. 新增的「AI 模拟面试」（`/api/mock/create_ai`，题目由 KB+JD 生成）；
2. 现有的「基于复盘记录的模拟面试」（`/api/mock/create`，题目从 `interview_records` 抽取）。

两者都通过同一开关 `config.enable_followup` 与同一套 `/api/mock/answer` 追问逻辑驱动；区别仅在**追问检索的知识库上下文**：AI 入口本就有 KB，记录入口若用户也建了知识库则一并利用，没有则 `kb_context=''` 优雅降级（仅凭「基础题+回答」追问）。

### 9.3 设计决策

**(决策一) 动态追问 vs 预生成追问 —— 推荐「动态」。**
- **动态（推荐）**：用户答完基础题后，用「基础题 + 用户真实回答 + 知识库上下文」调 LLM 生成追问。追问**对真实回答做出反应**，这才是追问的价值所在。
- 预生成：出题时就为每道基础题静态生成几条追问。简单，但追问与真实回答无关，体验弱。仅作降级备选。

**(决策二) 落在哪条作答链路 —— 一期落「文字作答」链路。**
- 现有 `POST /api/mock/answer`（文字）是**逐题即时评分**（`evaluate_answer` 同步调豆包），天然适合「答完即生成追问」。
- 现有 `POST /api/mock/finish_with_audios`（语音）是**结束时批量上传 + 批量评分**，答案直到最后才知道，**无法在过程中追问**。
- 故：
  - **一期**：在文字作答链路实现动态追问（改动小、复用即时评分）。
  - **二期（可选）**：新增逐题语音作答端点（每题 ASR→评分→追问），让语音面试也具备追问；工作量更大，单列。

**(决策三) 追问深度与数量控制（防无限追问）。**
- 每道基础题最多追问 `max_followups`（默认 2）条。
- 追问深度 `followup_depth`（默认 1）：即追问**不再**对追问继续追问（depth=1）。如需多层可调大。
- AI 可判定「回答已充分」而返回 0 条追问（不强制凑数）。
- 以上参数存 `mock_sessions.config`，由**两个创建端点**写入：`/api/mock/create_ai`（AI 入口，默认开）与 `/api/mock/create`（记录入口，新增同名可选参数，默认开）。

### 9.4 数据模型（复用现有 JSON，不加列）
- 继续复用 `mock_sessions.questions` / `optimized_answers` 两个**扁平有序数组**——`next_question` / `current_index` / `finish_with_audios` 全部按下标遍历，无需改其语义。
- 追问生成后，**动态插入**到当前题之后：在 `questions` 和 `optimized_answers` 的 `current_index+1` 位置插入追问项，并 `UPDATE` 回该行。`next_question` 读 `questions[current_index]` 会自然把追问作为下一题发出。
- 在 `config` 中新增**与 `questions` 平行的元数据** `question_meta: list`，每项 `{type: "base"|"followup", parent_index: int|None, focus: str}`，用于：① 前端区分「追问」标识；② 限制每道基础题的追问数与深度；③ 报告中分组展示。
- **续答兼容**：追问已持久化进 session 行，现有 `GET /api/mock/resume` 按行返回进度，刷新后自然恢复，无需改动。

### 9.5 后端实现

**(a) 新增服务函数 `services/ai_interview_service.py`：**
```python
async def generate_followup_questions(
    base_question: str,
    user_answer: str,
    kb_context: str,
    level: str,
    max_followups: int = 2,
) -> list[dict]:
    """顺着用户回答生成 0~max_followups 条追问。
       每项 {question, reference_answer, focus}，reference_answer 同样带【参考回答】标记。
       回答已充分时返回 []。"""
```
- 复用 `call_deepseek_v4_flash` + `extract_json_from_text` / `safe_json_loads`。
- 追问专用 system prompt 要点：扮演面试官，针对**回答中含糊/缺量化/有亮点可深挖**之处提问；难度随 `level`；不重复基础题；`reference_answer` **必须**带 `【参考回答】` 标记（与 §4.5 同，保证报告复用）。
- KB 上下文：可复用本场出题时的检索结果，或以 `base_question + user_answer` 为 query 再次 `get_kb_context`（更聚焦，推荐）。

**(b) 扩展 `POST /api/mock/answer`（`routers/mock.py`）：**
- 现逻辑：取当前题与参考答案 → `evaluate_answer` 评分 → `save_response` → `update_session_progress`。
- 增量：评分保存后，读 `config`：若 `enable_followup` 且 当前题为 `base` 且 其已生成追问数 < `max_followups` 且 深度允许 →
  1. `await generate_followup_questions(base_q, user_answer, kb_context, level, max_followups)`；
  2. 将返回项插入 `questions` / `optimized_answers` 的 `current_index+1` 处，并向 `question_meta` 写入 `{type:"followup", parent_index:<base idx>}`；
  3. `UPDATE mock_sessions`；
  4. 响应体新增 `followups: [{question, focus}]` 与 `total_questions`（动态变化），前端据此刷新进度与题数。
- **此逻辑对两种 session 通用**：因为它只读 session 的 `config.enable_followup` 与 `question_meta`，不关心题目来源。故 AI 入口与记录入口共用同一段代码，无需分叉。
- 兼容：`enable_followup=false`（或 `config` 无该字段的历史 session）时，行为与现在完全一致。
- `kb_context` 取法：以 `base_question + user_answer` 为 query 调 `get_kb_context(user_id, ...)`；用户无知识库时返回 `''`，追问仅凭题目+回答生成。
- 性能：该请求本就同步调一次豆包评分，再加一次追问 LLM（~2–5s），可接受；如需更快可把追问放进 §2.4 的 `create_task` 异步推送，但会让「下一题」等待，故一期同步。

**(c) 两个创建端点都要写入追问配置与初始化 `question_meta`：**
- `services/mock_service.py` `create_mock_session(...)`（§4.7a 已要扩展）：**统一**在此初始化 `config.enable_followup/max_followups/followup_depth` 与 `question_meta`（按 `questions` 长度生成全 `base` 项），使**任何**经它创建的 session（AI 与记录入口都调它）天然带追问元数据。
- `POST /api/mock/create_ai`（§4.6）：`CreateAIRequest` 增 `enable_followup: bool = True`、`max_followups: int = 2`、`followup_depth: int = 1`，透传给 `create_mock_session`。
- `POST /api/mock/create`（现有记录入口）：请求模型/参数新增同名可选项（默认 `enable_followup=True`），透传给 `create_mock_session`——**这就是「把追问回填到原有模拟面试」的落点**，无需改动答题/报告链路。

### 9.6 报告复用
追问被插入 `questions` / `optimized_answers` 并正常作答 → 进入 `mock_responses` → 报告流程不变。`reference_answer` 带 `【参考回答】` 标记，`batch_evaluate_answers` / 单题评分均可原样解析。报告页可借 `question_meta` 把追问缩进展示在其基础题下。

### 9.7 前端接入（新 `static/ai_interview.html` 与 现有 `static/mock_interview.html` 同步改）
- 两个页面的逐题作答处都改：`POST /api/mock/answer` 返回的 `followups` / `total_questions` → 动态更新「第 X / N 题」与进度条。
- 渲染当前题时读 `question_meta[current_index].type`，为追问加「↳ 追问」标识。
- 其余 `start → next_question → answer → 报告` 流程不变。
- 因追问逻辑在后端按 `config` 驱动，**前端两页改动一致**，可抽成共用 JS。

### 9.8 验证（追加，覆盖两个入口）
1. AI 入口出题：`create_ai {..., enable_followup:true, max_followups:2}`，确认 `config` 含追问参数、`question_meta` 初始全 `base`。
2. 答基础题：`POST /api/mock/answer` 给一个**含糊**回答 → 响应 `followups` 非空、`total_questions` 增加；查 `mock_sessions.questions` 长度增加、`question_meta` 出现 `followup`。
3. 续答下一题：`GET /api/mock/next_question` 返回的正是刚插入的追问。
4. 充分回答：给一个**详尽**回答 → `followups` 可为 `[]`（不强凑）。
5. 上限：同一基础题不超过 `max_followups`；追问不再触发新追问（depth=1）。
6. 报告：完成后报告含追问题及其分数/参考答案，按基础题分组展示。
7. **记录入口回填**：用现有 `POST /api/mock/create`（默认 `enable_followup=true`）建 session，重复步骤 2–3，确认**原有模拟面试**同样能在答完后追问（无 KB 时 `kb_context=''` 仍可追问）。

### 9.9 风险（追加）
| 风险 | 等级 | 应对 |
|------|------|------|
| 追问导致单次 `answer` 延迟变高 | 中 | 一期同步可接受；过慢则改异步 SSE 推送追问 |
| 追问无限/过多，面试冗长 | 中 | `max_followups` + `followup_depth` 双重限制；AI 可返回 0 条 |
| 语音链路无法过程中追问 | 中 | 一期仅文字链路；语音追问列二期（逐题 ASR 端点） |
| 动态改 `total` 与前端进度不同步 | 低 | `answer` 响应回传最新 `total_questions`，前端以此为准 |
