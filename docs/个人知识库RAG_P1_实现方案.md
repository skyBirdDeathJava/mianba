# 个人知识库（RAG）— P1 实现方案

> 状态：待评审（基于总方案《个人知识库 + AI 对话面试（动态追问）— 实现方案》P1 阶段展开）
> 阶段：P1 个人知识库（上传 / 入库 / 检索 + 报告自动回灌）
> 适用分支：`feat/ai-dialogue-interview`
> 涉及目录：`backend/`
> 关联：`docs/个人知识库+AI出题_实现方案.md`（总方案 §4、§9、§12、§14）

> **一句话**：把"个人素材"（简历 / 项目 / 面经 / 模拟面试报告）切块、向量化、存 MySQL，面试出题时用暴力余弦取相关片段做上下文——可选依赖，无库则冷启动走通用出题。

---

## 一、产品需求说明（PRD）

### 1.1 定位

个人知识库是对话式 AI 面试的**可选素材层**，不是独立产品模块：

- **有库**：AI 基于用户真实经历出题（"讲一个你简历上的项目"），追问能贴真实项目细节；
- **无库（冷启动）**：走通用出题模式 B，功能完整可用；
- **数据飞轮**：模拟面试结束自动把报告回灌知识库，下次面试更贴用户，报告即素材、素材即出题源。

### 1.2 用户故事

| # | 角色 | 用户故事 | 对应功能 |
|---|------|---------|---------|
| US1 | 求职者 | 上传简历/项目说明/面经，构建我的素材库 | 文档上传 |
| US2 | 求职者 | 管理知识库：查看已入库文档、删除错误上传 | 列表/删除 |
| US3 | 求职者 | 面试官在 AI 面试中引用我真实的项目细节出题 | 检索取上下文 |
| US4 | 求职者 | 模拟面试结束后，我的回答与参考回答自动进知识库，下次出题更贴合 | 报告自动回灌 |
| US5 | 求职者 | 想针对某岗位（如"后端"）练，检索优先取该岗位相关素材 | 按 position 过滤 |

### 1.3 功能需求（FR）

- **FR1 文档上传**：支持 `.txt / .docx / .pdf / .jpg / .jpeg / .png`；上传时可选标注公司、岗位（强信号元数据）；异步入库，状态可见（processing → ready / failed）。
- **FR2 入库管线**：文本抽取（复用 `extract_text_from_resume`）→ 小分块（600 字符、重叠 120）→ 批量嵌入（DashScope text-embedding-v3，批 10）→ 写入 `kb_documents` / `kb_chunks`。
- **FR3 知识库管理**：列表（含状态/来源/分块数/时间）、删除（级联删 chunks）。
- **FR4 检索取上下文**：`get_kb_context(user_id, query, top_k=6, max_chars=4000, position=None)`，支持按岗位过滤；库空或检索为空优雅返回空串。
- **FR5 报告自动回灌**：模拟面试完成生成报告后，QA 对（问题+原回答+参考回答）自动入库（source_type=`mock_report`），失败不阻塞主流程。
- **FR6 溯源**：检索结果带 chunk_id / doc_id，供 P2 出题时做引用溯源。

### 1.4 非功能需求（NFR）

- **数据隔离**：所有查询/删除带 `user_id` 条件，chunk 表同样按 user_id 隔离，越权删除返回 404。
- **性能**：单用户 chunk 量级（to C 数百~数千），MySQL JSON 暴力余弦可接受；检索冷启动（首次需拉全量 chunk + 一次查询嵌入）。
- **可用性**：入库失败置 `failed` + 错误信息，不误删文档；回灌失败静默降级，不影响模拟面试主链路。
- **成本**：每条 chunk 存一次 embedding；检索每次 1 次查询嵌入 + 全量余弦，无额外存储/服务（不上 Milvus/Redis）。

### 1.5 验收标准（对应总方案 §12 第 1、2、10 项）

1. 建表成功（`kb_documents` / `kb_chunks`）；
2. 上传 .txt/.docx/.pdf 均可入库，列表见 ready，删除生效；
3. 检索能取到与 query 语义相关的块，且可按 position 过滤；
4. 模拟面试 finish 后，知识库自动多出一条 `mock_report` 文档；
5. 无库用户走通用出题（P2 验证，P1 保证检索降级返回空串不报错）。

---

## 二、范围界定

### 2.1 P1 交付范围

- 知识库 3 个管理 API（upload / list / delete）
- 入库 / 检索 / 降级服务（embedding_service + kb_service）
- 模拟报告自动回灌
- 前端：独立页 `static/kb.html`（上传/列表/删除，不并入 profile.html）
- 配置：embedding 相关 .env 项

### 2.2 明确不做（P1 边界）

| 项 | 归属 | 说明 |
|----|------|------|
| LangGraph 出题 / 追问 | P2/P3 | P1 只保证"检索可用"，不接出题 |
| 面试复盘记录回灌（`interview_record`） | P1 可选 | 总方案标"可选"，P1 先做 mock_report，interview_record 同接口预留 |
| 去重 / 间隔重复 | P4 | 总方案 §7 |
| 向量数据库（Milvus/Qdrant） | 长期不做 | to C 轻量，MySQL JSON 暴力余弦 |
| LLM 元数据抽取（company/position） | P1 简化 | 先靠用户上传标注（强信号），LLM 弱信号抽取列 P1.4 可选 |
| 语音链路 | 二期 | 总方案 §0.2 |

---

## 三、现状盘点（差距分析）

> 结论：P1 代码骨架**已实现且未提交**（`feat/ai-dialogue-interview` 工作区），本阶段核心新增是**报告自动回灌**与**前端管理页**，其余为评审补强。

| 模块 | 现状 | 差距 |
|------|------|------|
| 表结构 `kb_documents` / `kb_chunks` | ✅ `database.py:519-565` 已建表 | 无 |
| Embedding 配置 | ✅ `config.py:54-58`（provider/model/dim/batch） | 无 |
| 路由注册 | ✅ `main.py` 已注册 `kb` / `ai_interview` | 无 |
| `embedding_service.py` | ✅ embed / chunk / cosine / retrieve 完整 | 评审补强（见 §6.1） |
| `kb_service.py` | ✅ ingest / list / delete / get_kb_context / qa_pairs_to_text 完整 | 补 `ingest_mock_report` 回灌入口（§6.4） |
| `routers/kb.py` | ✅ upload / list / delete 三端点 | 无 |
| **报告自动回灌** | ❌ `mock_report_service` / `mock.py` 无调用 | **待实现（本阶段核心）** |
| **前端知识库管理页** | ❌ 未实现（独立页 `static/kb.html`，不并入 profile.html） | **待实现** |
| 元数据 LLM 抽取 | ❌ 未实现 | P1.4 可选，不影响主链路 |
| 依赖 | `requirements.txt` 已含 numpy？ | 确认 `numpy`、`openai` 在依赖中（embedding_service 已 import） |

---

## 四、总体架构与数据流

```
用户上传(简历/项目/面经) ──► /api/kb/upload ──► ingest_document
                                                ├─ extract_text_from_resume(复用)
                                                ├─ chunk_text (600/120)
                                                └─ embed_texts (DashScope, 批10)
                                                     ▼
模拟面试 finish ──► create_mock_report ──► ingest_mock_report(qa_pairs_to_text) ──► kb_documents + kb_chunks
                                                     ▲
                                                     │  (失败 try/except 静默，不影响主流程)
   [P2 出题]  retrieve_relevant_chunks(user_id, query, top_k, position)
              ──► embed_query ──► 暴力余弦排序 ──► 取 top_k 块 ──► get_kb_context 拼上下文
                                                     │
                                         降级：库空 → 返回 '' → 通用出题模式 B
```

**关键设计**：
- 文本优先（报告回灌走 `text` 参数），文件优先（用户上传走 `file_path`），两者在 `ingest_document` 统一。
- 检索不依赖向量库：单用户全量 chunk 拉出 → numpy 暴力余弦 → 排序取 top_k。to C 量级够用。

---

## 五、数据模型

> 表已在 `database.py` 建好，此处为**方案说明**与迁移注意点，无需重复建表。

### 5.1 kb_documents（文档表）

| 字段 | 类型 | 说明 |
|------|------|------|
| `doc_id` | VARCHAR UNIQUE | 主键（uuid） |
| `user_id` | VARCHAR | 隔离键，**所有操作必带** |
| `source_type` | VARCHAR | `upload` / `mock_report` / `interview_record` |
| `source_ref` | VARCHAR | 来源引用（报告回灌存 `report_id`） |
| `title` | VARCHAR | 文档标题 |
| `company` / `position` | VARCHAR | 元数据（上传时标注，可空） |
| `original_filename` / `file_type` | VARCHAR | 上传文件信息 |
| `text_length` / `chunk_count` | INT | 统计 |
| `status` | VARCHAR | `processing` / `ready` / `failed` |
| `error_message` | TEXT | 失败原因（截 500） |

### 5.2 kb_chunks（分块表）

| 字段 | 类型 | 说明 |
|------|------|------|
| `chunk_id` | VARCHAR UNIQUE | 主键（uuid） |
| `doc_id` | VARCHAR | 归属文档 |
| `user_id` | VARCHAR | 隔离键 |
| `chunk_index` | INT | 块序号 |
| `content` | TEXT | 块文本 |
| `embedding` | JSON | 向量（1024 维） |
| `embed_model` | VARCHAR | 形如 `dashscope:text-embedding-v3`，**模型变更需全量重嵌** |
| `meta_position` | VARCHAR | 冗余 position，供检索过滤（避免 JOIN） |

### 5.3 迁移注意点

- 已存在生产库时：建表为 `CREATE TABLE IF NOT EXISTS`，幂等，直接跑 `init_db` 即可，无额外迁移。
- `kb_chunks.embedding` 为 JSON 列：现有 `retrieve_relevant_chunks._parse_emb` 已兼容字符串/列表两种形态，无需处理旧数据（无旧数据）。

---

## 六、模块设计

### 6.1 `services/embedding_service.py`（已实现 ✅）

| 函数 | 说明 |
|------|------|
| `embed_texts(texts)` | 批量嵌入，按 `EMBEDDING_BATCH`(10) 分批，按 index 排序保序 |
| `embed_query(query)` | 单条查询嵌入 |
| `chunk_text(text, 600, 120)` | KB 小分块：按行打包 + 尾部重叠 120 字符，避免截断语义 |
| `cosine_similarity(a, b)` | numpy 余弦，零向量返回 0 |
| `retrieve_relevant_chunks(user_id, query, top_k=6, position=None)` | 全量拉取→余弦→排序→top_k；支持 position 过滤 |

**评审补强（P1 内）**：
1. **重复检索优化（可选）**：`retrieve_relevant_chunks` 每次全量拉该用户全部 chunk。可加 `LIMIT` 兜底（如最多扫描 2000 块）防单用户异常膨胀，不改变正确性。
2. **空 query 保护**：`embed_query` 对空串可提前返回 `[]`，避免无效调用。
3. **embed 失败重试**：DashScope 偶发限流，`embed_texts` 对批次失败可做一次指数退避重试（P1 可选）。

### 6.2 `services/kb_service.py`（已实现 ✅）

| 函数 | 说明 |
|------|------|
| `ingest_document(user_id, source_type, source_ref, title, text, file_path, file_ext, company, position, tos_url, original_filename)` | 统一入库：先插 `kb_documents(processing)` → 抽文本/分块/嵌入 → 批量插 chunks → 置 `ready`；异常置 `failed` 后抛出 |
| `qa_pairs_to_text(qa_pairs)` | 报告 QA 对序列化为可检索文本（问题/回答/参考回答） |
| `list_documents(user_id)` | 按创建时间倒序 |
| `delete_document(user_id, doc_id)` | 级联删 chunks + 文档，越权返回 False |
| `get_kb_context(user_id, query, top_k=6, max_chars=4000, position=None)` | 检索拼接，库空返回 `''` |

**评审补强**：
1. **list 分页**：目前全量返回，P1 可加 page/page_size（与 mock 报告列表对齐），或暂缓（to C 文档数少）。
2. **回灌幂等**：同 `source_ref` 重复回灌会产生重复文档。P1 建议：`ingest_mock_report` 前查 `source_ref` 已存在则跳过（防重复）。

### 6.3 `routers/kb.py`（已实现 ✅）

- `POST /api/kb/upload`：校验扩展名 → 存临时文件 → `run_in_executor` 异步 ingest → 返回 `doc_id`；`finally` 清理临时文件。
- `GET /api/kb/list`：返回文档列表。
- `DELETE /api/kb/{doc_id}`：越权/不存在返回 404。

### 6.4 报告自动回灌（**待实现，本阶段核心新增**）

**6.4.1 回灌入口（kb_service.py 新增）**

```python
def ingest_mock_report(user_id, report_id, title, qa_pairs, position=None):
    """模拟面试报告回灌：source_type=mock_report，source_ref=report_id"""
    with get_db() as conn:
        exist = get_one(conn, "kb_documents",
                        condition_expr="user_id=%s AND source_type=%s AND source_ref=%s",
                        condition_values=[user_id, "mock_report", report_id])
        if exist:                      # 幂等：已回灌过则跳过
            return exist["doc_id"]
    text = qa_pairs_to_text(qa_pairs)
    if not text or not text.strip():
        return None
    return ingest_document(user_id, "mock_report", source_ref=report_id,
                           title=title or "模拟面试报告", text=text, position=position)
```

> 预留 `ingest_interview_record(...)` 同构（source_type=`interview_record`），P1 不接线，接口就位。

**6.4.2 调用点（routers/mock.py:355 `create_mock_report` 之后）**

```python
report_id = create_mock_report(...)

# 报告自动回灌知识库（失败不影响主流程）
try:
    await loop.run_in_executor(None, partial(
        ingest_mock_report, user["user_id"], report_id,
        f"模拟面试报告", qa_pairs, None))
except Exception as e:
    print(f"[KB] mock_report ingest failed: {e}")
```

**要点**：
- 用 `run_in_executor` 后台执行，**不阻塞** finish 接口返回；
- try/except 静默降级，回灌失败用户仍能正常拿到报告；
- `position` 一期传 `None`（缺失降级全库检索）；若会话 `config` 已有 position 则透传。

**6.4.3 回灌失败的补偿**：P1 不强做队列。若需补，可加一条 `pending_ops` 记录或日志落盘，二期（P5 轻量评测）再补重试。风险见 §13。

---

## 七、元数据治理（company / position）

| 信号 | 来源 | 强度 | P1 动作 |
|------|------|------|--------|
| 强信号 | 上传时表单标注（`routers/kb.py` 已支持 company/position 参数） | 高 | ✅ 已实现 |
| 弱信号 | LLM 从文档全文抽取 | 低 | P1.4 可选：`extract_metadata(text)` 返回 `{company, position}`，入库前填充；抽取失败保持空 |

**降级策略**：company/position 为空时，检索不过滤（全库）；`meta_position` 为空行不过滤。弱信号只做"填充/排序"，不做硬过滤。

---

## 八、配置与环境

`.env` 新增项（`config.py:54-58` 已读）：

```ini
# Embedding（个人知识库 RAG）
EMBEDDING_PROVIDER=dashscope    # dashscope | ark
EMBEDDING_MODEL=text-embedding-v3
EMBEDDING_DIM=1024              # 与模型输出维度一致
# 批次大小 10 为代码常量（DashScope 上限），如需调整改 config.EMBEDDING_BATCH
DASHSCOPE_API_KEY=sk-xxx        # 复用现有
```

**注意事项**：
- `text-embedding-v3` 按维度计费，1024 维默认即可；
- 换模型/换维度必须**全量重嵌入**（chunk 表 `embed_model` 用于识别），P1 提供说明即可，不做自动迁移。

`requirements.txt`：`numpy`（第 22 行）、`openai`（第 12 行）、`langgraph`/`langchain-core` 已确认在依赖中（embedding_service 已 import），**无需补加**。

---

## 九、接口契约

### 9.1 `POST /api/kb/upload`

**请求**：`multipart/form-data`
| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `file` | File | 是 | `.txt/.docx/.pdf/.jpg/.jpeg/.png` |
| `title` | Form | 否 | 缺省用文件名 |
| `company` | Form | 否 | 强信号元数据 |
| `position` | Form | 否 | 强信号元数据 |

**响应 200**
```json
{ "success": true, "doc_id": "…", "title": "我的简历.pdf" }
```
**错误**：400 不支持类型；500 入库失败（状态置 failed）。

### 9.2 `GET /api/kb/list`

**响应 200**
```json
{ "success": true, "documents": [
  { "doc_id": "…", "source_type": "upload", "title": "…",
    "company": "…", "position": "后端", "chunk_count": 12,
    "status": "ready", "created_at": "2026-08-17T…" }
] }
```

### 9.3 `DELETE /api/kb/{doc_id}`

**响应**：200 `{"success": true}`；404 不存在/越权。

> 检索接口 `get_kb_context` 为**内部服务函数**，由 P2 出题直接调用，不暴露 HTTP（P1 无独立检索端点）。

---

## 十、前端（独立页 `static/kb.html`）

新建独立知识库管理页 `static/kb.html`（不并入 `profile.html`），`main.py` 挂静态路由（如 `GET /kb` → 返回该页）：

1. **上传**：文件选择 + 可选填公司/岗位 → `POST /api/kb/upload`（复用现有 upload fetch 封装，可从 profile.html 抽公共函数）；
2. **列表**：`GET /api/kb/list` 渲染卡片/表格，展示标题、来源（上传/模拟报告）、岗位、分块数、状态、时间；`ready` 绿色、`failed` 红色（hover 显示 error_message）、`processing` 加载态；
3. **删除**：确认弹窗 → `DELETE /api/kb/{doc_id}` → 刷新列表；
4. 上传后轮询列表直到状态非 `processing`（或首次即返回 ready）。

> P1 前端从简：不做预览、不做检索测试框（检索由 P2 出题验证）。

---

## 十一、实施步骤

| 里程碑 | 内容 | 交付验证 |
|--------|------|---------|
| P1.1 依赖与配置 | 确认 requirements（numpy/openai）；填 .env（EMBEDDING_*） | 服务可启动，建表 OK |
| P1.2 既有代码评审补强 | §6.1/6.2 补强项（LIMIT 兜底、幂等、分页可选） | 单测/手测通过 |
| P1.3 报告自动回灌 | `ingest_mock_report` + mock.py 接入点 | finish 后 KB 多一条 mock_report |
| P1.4 元数据弱信号（可选） | LLM 抽取 company/position 填充 | 上传后元数据有值 |
| P1.5 前端管理页 | 新建独立页 `static/kb.html`（上传/列表/删除）+ 挂静态路由 | 页面可完整操作 |

> 每步独立可交付；P1.3 是数据飞轮闭环，优先级最高。

---

## 十二、验证方案

### 12.1 环境准备
1. `.env` 配 `DASHSCOPE_API_KEY` + `EMBEDDING_PROVIDER=dashscope`；
2. `python -c "from database import init_db; init_db()"` 建表（幂等）。

### 12.2 手工验证步骤
```bash
# 1. 上传 txt
curl -F "file=@resume.txt" -F "position=后端" http://localhost:8000/api/kb/upload
# 2. 列表（应见 ready、chunk_count>0）
curl http://localhost:8000/api/kb/list
# 3. 检索（python REPL）
from services.kb_service import get_kb_context
print(get_kb_context("<user_id>", "我做过的高并发项目", position="后端"))
# 4. 越权删除
curl -X DELETE http://localhost:8000/api/kb/别的用户的doc_id  # 404
# 5. 报告回灌：完成一次模拟面试 finish，再查 list 应出现 source_type=mock_report
# 6. 降级：新用户（无 KB）get_kb_context 返回 ''
```

### 12.3 边界用例
- 上传不支持类型 → 400；
- 上传空/图片无文字 → 入库失败置 `failed`，列表可见错误信息；
- 同一报告重复 finish → 不重复回灌（幂等）；
- 回灌期间删除源文档 → 不冲突（chunks 已按 doc_id 隔离）。

---

## 十三、风险与对策

| 风险 | 等级 | 应对 |
|------|------|------|
| Embedding 模型 id / 维度不匹配账号 | 高 | config 化；上线前核对 `EMBEDDING_MODEL` 与账号权限、`EMBEDDING_DIM` |
| 回灌噪声累积（报告含低分回答） | 中 | `source_type` 区分来源，P4 去重/降权（总方案 §13） |
| 暴力余弦随 chunk 增长变慢 | 中 | to C 量级可接受；LIMIT 兜底 + 按 position 过滤（P1 已含） |
| DashScope 批量嵌入限流 | 中 | 分批（已做）；批次失败重试（P1 可选补强） |
| 重复回灌产生重复素材 | 中 | `source_ref` 幂等跳过（§6.4.1） |
| 元数据缺失致检索不准 | 中 | 降级全库检索；强信号标注引导（上传表单） |
| 换 embedding 模型 | 低 | `embed_model` 字段标记；说明需全量重嵌 |

---

## 十四、与 P2 衔接（出题如何使用 KB）

P1 交付后，P2 出题链路直接消费：

- 模式 A：`retrieve_relevant_chunks(user_id, query, top_k=6, position=config.position)` → `get_kb_context` 拼上下文 → 注入出题 prompt（"基于以下素材生成新题，用考点不用原题"）；
- 溯源：检索结果带 `chunk_id/doc_id`，P2 可回显"依据你的 XX 素材"增强真实感；
- 降级：P1 已保证无库返回 `''`，P2 判断上下文为空即走模式 B 通用出题。

---

## 十五、待补清单（下一轮评审填充）

- [ ] §6.4 回灌接入点代码与 mock.py 合并时机的最终确认（report QA 评估完成后 vs 报告生成时）
- [ ] §6.1 检索 LIMIT 兜底阈值定稿（2000？）
- [x] §8 numpy / openai 依赖已确认（requirements.txt 已含，无需补）
- [x] §10 前端取舍已定：独立页 `static/kb.html`（不并入 profile.html）
- [ ] §12 完整自动化测试（pytest：ingest/retrieve/幂等/降级）
