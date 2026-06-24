# 个人知识库（RAG）+ AI 面试官出题 — 实现方案

> 状态：设计稿（待评审）  
> 适用分支：基于 `main`  
> 涉及目录：`backend/`

---

## 1. 背景与目标

### 1.1 现状
当前的「模拟面试」**并不会出题**——它只是把用户已有面试录音里抽取出来的问答（`interview_records.qa_pairs`）拿来重练：

- `routers/mock.py` 的 `POST /api/mock/create` 读取某条 `interview_records` / `mock_interview_reports`，把其中的 `question.text` 当题目、`optimized_answer` 当参考答案，写入一个 `mock_sessions` 行。
- 之后 `start → next_question → answer / finish_with_audios → report` 是一套**通用的作答/评分/报告流程**，与「题目从哪来」无关。

### 1.2 目标
新增一个**全新能力**：

1. **个人知识库**：用户上传文档（简历 / 项目 / 笔记等），系统抽取文本、切块、向量化入库。
2. **AI 面试官出题**：结合 **个人知识库 + 目标岗位 / JD / 难度**，由大模型**主动生成一批面试题**（含参考答案），用户逐题作答后产出评分报告。

### 1.3 已确认的产品决策
| 决策项 | 结论 |
|--------|------|
| 出题依据 | **知识库 + 岗位/JD/难度** 两者结合 |
| 知识库形态 | **RAG 向量检索**（语义检索，非全文拼接） |
| 交互方式 | **一次性出 N 题**，逐题作答 → 评分报告（复用现有 mock 流程） |
| 计费 | **暂不计费**，登录即可用 |

### 1.4 预期结果
- 新增两条链路：**知识库管理** + **AI 出题面试**。
- 作答 → 评分 → 报告**完全复用**现有 `mock.py` / `mock_service.py` / `mock_report_service.py`。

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

### 4.7 需改动的现有代码（两处，均为加 guard / 可选 kwarg，非重写）

**(a) `services/mock_service.py` `create_mock_session`**  
现签名 `(user_id, record_id, questions, optimized_answers=None, max_duration=0)`，且硬编码 `title="模拟面试"`。  
→ 扩展为可选 `title=None, position=None, level=None`（默认 None，向后兼容），写入对应列（`title` 缺省时仍用「模拟面试」），使 AI session 可区分、标题用岗位名。这是**唯一**对现有 service 函数的改动。

**(b) `routers/mock.py` `finish_with_audios`**  
现会 `get_interview_record(session["record_id"])`，AI session 无 interview record。  
→ 加 guard：`record_id` 为空 / `"ai"` 时跳过该查询，标题取 `session["title"]`。  
`create_mock_report` / `get_previous_session` 以空 `record_id` 查询自然为 no-op（"上一次对比" 退化为无，报告仍按 `user_id` 正常保存/列出）。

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

### 5.2 AI 出题入口
扩展 `static/mock_interview.html`，新增「AI 出题」模式：
1. 表单：岗位、JD、难度（basic/intermediate/advanced）、题数；
2. `POST /api/mock/create_ai` → 得 `task_id`；
3. `new EventSource('/api/task/stream/' + task_id)`，显示进度，终态读 `result.session_id`（**首个前端 SSE 消费点**，参考面试分析页的事件解析代码）；
4. 拿到 `session_id` 后**复用页面已有函数**：`start → next_question → 录音 → finish_with_audios → 渲染报告`（仅创建调用变了）。

---

## 6. 关键文件清单

| 文件 | 改动 |
|------|------|
| `backend/database.py` | 新增 `kb_documents`、`kb_chunks` |
| `backend/config.py` | 新增 embedding 配置 |
| `backend/services/embedding_service.py` | 新建：embed / chunk / retrieve / cosine |
| `backend/services/kb_service.py` | 新建：ingest / list / delete / get_kb_context（复用 `extract_text_from_resume`） |
| `backend/services/ai_interview_service.py` | 新建：`generate_interview_questions` + prompt（复用 `call_deepseek_v4_flash`） |
| `backend/routers/kb.py` | 新建：上传 / 列表 / 删除 |
| `backend/routers/mock.py` | 加 `/api/mock/create_ai` + `finish_with_audios` guard |
| `backend/services/mock_service.py` | `create_mock_session` 加可选 `title/position/level` |
| `backend/main.py` | 注册 `kb.router` |
| `backend/requirements.txt` | 加 `numpy` |
| `backend/static/profile.html` | 知识库管理 UI |
| `backend/static/mock_interview.html` | AI 出题模式 UI |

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
