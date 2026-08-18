# 个人知识库 + AI 对话面试（动态追问）— 实现方案

> 状态：骨架稿（结构待评审，细节后补）
> 适用分支：基于 `main`
> 涉及目录：`backend/`
> 关联：`docs/技术方案_企业级.md`（企业级选型参照，to C 本期不引重基建）

> **本文档取代旧 MVP 设想**：从"MySQL JSON + 单 prompt 出题 + 追问回填"升级为"个人知识库（可选）+ LangGraph 最小 Agent + 动态追问 + 间隔重复"的对话式面试整合方案。

---

## 0. 已确认决策

### 0.1 三条核心技术决策
1. **采用 Agent，且直接上 LangGraph**（最小状态图，非多 Agent，不堆重基建）。
2. **代替现有固定题 mock**：模拟面试整体升级为对话式，不再有"固定题按 `current_index` 发"模式；原"基于复盘记录重练"由"从知识库（含该复盘报告）出题 + 追问"覆盖，**功能增强不丢失**。
3. **个人知识库是可选依赖**：有库基于个人素材出题、追问贴真实经历；无库（冷启动）通用出题。可选依赖不是降级备选，是**冷启动入口与数据飞轮起点**。

### 0.2 产品决策表
| 决策项 | 结论 |
|--------|------|
| 功能定位 | 对话式 AI 面试（动态追问为核心），代替固定题 mock |
| 知识库依赖 | 可选；有库用素材，无库通用 |
| 知识库定位 | 出题素材 + 引用溯源；参考答案 AI 生成，不复用库内原文 |
| 追问依据 | 当前回答为主，知识库为辅；真实感 > 精准 |
| 出题方式 | 基于素材生成（用考点不用原题），非从库取题 |
| 抗重复 | 生成抗重 + 会话内/跨会话去重 + 冷库通用模式补多样性 |
| 间隔重复 | 遗忘曲线推荐"该复习的题"（to C 成长感卖点） |
| 一期作答 | 文字链路（复用同步评分）；语音追问列二期 |
| 基建 | to C 轻量：MySQL JSON 暴力余弦，不上 Milvus / Langfuse / Redis+arq |

---

## 1. 背景与痛点
1. 现有 mock 固定题机制（`mock_sessions.questions` + `current_index` 游标），AI 不据回答改变走向。
2. 产品承诺"逐题追问"未兑现（后端无追问逻辑）。
3. 固定题重练是"做题机器"，离真实面试远。
4. 答不好只体现为一个分，练不出薄弱点。
5. 现有 `interview_records` / `mock_interview_reports` **无结构化公司/岗位字段**，元数据需补。

---

## 2. 是否采用 Agent
**结论：采用最小 Agent（LangGraph 状态图）。**

必须用 Agent 的理由：①决策依据是运行时回答（出题时未知，单 prompt 做不到）；②需跨轮状态；③决策是多条件分支；④中途刷新续答需恢复。

最小化边界（不堆基建）：单 Agent + 状态图；评分/出题/检索是工具函数；不上 Milvus/Langfuse/Redis+arq（一期）。

> 细节待补：不用 Agent 的对比论证、LangGraph vs 自写状态机取舍。

---

## 3. 整体架构

### 3.1 数据飞轮
```
复盘报告(真实面试ASR) ┐
模拟面试报告          ├─► 个人知识库(RAG) ─► 出题(基于素材生成)
用户上传(简历/项目/面经)┘            │
   ▲                                 ▼
   │                          对话式面试(动态追问)
   └──── 报告回灌知识库 ◄─────────────┘
                │
        跨会话去重 + 间隔重复(遗忘曲线)
```
飞轮起点 = 无库通用出题 → 报告回灌 → 下次个性化。通用模式必须好用。

### 3.2 Agent 状态机（LangGraph）
```
[Plan] → [Ask] → [Listen] → [Score] → [Decide] ┬─followup→ [Ask]
                                                 ├─next→ [Ask]
                                                 └─end→ [Report]
```
- 节点：plan / ask / listen / score / decide / report
- 工具：retrieve_kb / generate_question / evaluate_answer / decide_followup
- 持久化：状态写 `mock_sessions.config` + `questions` 数组，刷新走 resume 恢复

### 3.3 两种出题模式
| 模式 | 触发 | 出题 | 追问上下文 |
|------|------|------|------|
| A 依赖知识库 | 有库且选择依赖 | retrieve_kb 取素材→生成题 | 带 KB（贴真实项目） |
| B 通用 | 无库 / 选不依赖 | 凭岗位/JD/类型/难度生成 | 仅凭当前回答 |

追问依赖模式跟随初始题。

---

## 4. 个人知识库（RAG，轻量）

### 4.1 内容来源
| 来源 | source_type | 内容 |
|------|------|------|
| 复盘报告 | `interview_record` | qa_pairs（问题+原回答+参考回答+评分） |
| 模拟报告 | `mock_report` | qa_pairs（同上），自动回灌 |
| 用户上传 | `upload` | 简历/项目/面经，复用 `extract_text_from_resume` |

### 4.2 元数据治理（关键）
现状表无公司/岗位字段 → 入库时：①LLM 从 qa_pairs/full_text 抽取 company/position（弱信号）；②用户上传时标注（强信号）；③缺失降级全库检索。

### 4.3 数据模型（新增表）
- `kb_documents`：doc_id / user_id / source_type / source_ref / title / company / position / status / chunk_count ...
- `kb_chunks`：chunk_id / doc_id / user_id / content / embedding(JSON) / embed_model / meta_position ...

### 4.4 入库 / 检索 / 降级
- 入库：复用 `extract_text_from_resume` → 小分块 → DashScope 批量嵌入 → 存 MySQL JSON。
- 检索：`retrieve_relevant_chunks()`，取该用户全部块，numpy 暴力余弦。
- 降级：库空 `get_kb_context` 返回 `''`；可按 position 过滤。
- 自动回灌：模拟 finish 后 ingest mock_report；复盘完成时回灌 interview_record（可选）。

> 细节待补：完整建表 SQL、ingest/retrieve 函数签名、embedding 配置、chunk 策略。

---

## 5. 出题与抗重复
- **生成而非取题**：库提供考点，LLM 生成新题（同考点换角度/换深度/换相关考点）。
- **去重**：会话内 `config.covered_topics` + 已出题摘要；跨会话 `asked_questions_history` 降权/避开。
- **重复分有益/有害**：7 天内同题硬避开；经典高频题隔段时间重出做卖点。
- **冷库补多样性**：库内容少时混入模式 B 通用出题。

> 细节待补：出题 prompt 结构、avoid_topics 注入、去重相似度判定。

---

## 6. 动态追问
- **decide_followup**：输入（基础题/回答/评分/追问计数/难度）→ 输出 `{action: followup|next|end, followup_question, focus, reference_answer}`。
- **主次**：prompt 以 `base_question + user_answer` 为主、`kb_context` 为辅，KB 不主导追问方向（防退化为预设追问）。
- **防发散**：`max_followups`(默认2) + `followup_depth`(默认1) + 总轮数硬上限；AI 可返回 0 追问。
- 追问动态插入 `questions[current_index+1]`，`next_question` 天然发出。
- **承重**：`reference_answer` 必须带 `【参考回答】` 标记（报告链路 `batch_evaluate_answers` 按此切分）。

> 细节待补：decide_followup prompt、追问生成 prompt、question_meta 维护逻辑。

---

## 7. 间隔重复（遗忘曲线）— 归入 P4 阶段展开
> 本节不在 P1–P3 主体展开，推迟到 P4（见 §14）届时细化：`asked_questions_history` 建表、遗忘曲线算法（1d/3d/7d/15d）、复习入口 `review_suggestions`、薄弱点雷达与同考点分数趋势。

---

## 8. 数据模型总览
- **复用 `mock_sessions`**（不改表结构）：扩 `config`（mode/use_kb/position/exam_type/level/covered_topics/enable_followup/max_followups/followup_depth/question_meta）；追问插入 questions 数组。
- **新增**：`kb_documents` / `kb_chunks`（P1）；`asked_questions_history`（P4，见 §7）。
- **record_id guard**：AI session record_id=`"ai"`，依赖 record 的链路加 guard 跳过。

> 细节待补：完整建表 SQL、config 完整 JSON schema、迁移语句。

---

## 9. 后端模块清单

**新增 services**
- `embedding_service.py` — embed / chunk / retrieve / cosine
- `kb_service.py` — ingest / list / delete / get_kb_context
- `ai_interview_service.py` — 出题 / 追问 / 决策 / `run_interview_step` + LangGraph 图
- `review_service.py` — 间隔重复推荐

**新增 routers**
- `ai_interview.py` — create / next / answer / resume / finish / review_suggestions
- `kb.py` — upload / list / delete

**LangGraph 状态机**：见 §3.2

**改动现有**
- `mock_service.create_mock_session`：加可选 `title` / `config_extra`（向后兼容）
- `mock.py finish_with_audios`：加 `record_id=="ai"` guard
- mock 主流程被 `ai_interview` 对话式取代；mock_sessions 表与报告链路复用

**main.py / requirements**
- 注册 `ai_interview` / `kb` 路由
- 新增 `langgraph` / `langchain-core` / `numpy`

> 细节待补：各 service 完整函数签名、LangGraph 节点实现、router 端点请求/响应模型、配额扣减接入点。

---

## 10. 前端
- 新建 `static/ai_interview.html`：表单（岗位/类型/难度/题数/是否启用知识库/是否追问）→ 对话式作答 → 据响应渲染追问标识 / 新题 / 结束。
- `static/profile.html`：知识库管理（upload/list/delete，复用 upload_background fetch）。
- 报告页：追问按 `question_meta.type` 缩进 + 薄弱点雷达 + 分数趋势。

> 细节待补：页面交互流程、SSE/轮询选择、追问渲染、复习入口。

---

## 11. 文件清单
| 文件 | 改动 |
|------|------|
| `backend/database.py` | 新增 3 张表 |
| `backend/config.py` | embedding 配置 |
| `backend/services/embedding_service.py` | 新建 |
| `backend/services/kb_service.py` | 新建 |
| `backend/services/ai_interview_service.py` | 新建 |
| `backend/services/review_service.py` | 新建 |
| `backend/routers/ai_interview.py` | 新建 |
| `backend/routers/kb.py` | 新建 |
| `backend/services/mock_service.py` | `create_mock_session` 加可选参数 |
| `backend/routers/mock.py` | `finish_with_audios` guard；主流程被取代 |
| `backend/main.py` | 注册路由 |
| `backend/requirements.txt` | 加 langgraph/langchain-core/numpy |
| `backend/static/ai_interview.html` | 新建 |
| `backend/static/profile.html` | 知识库管理 UI |

---

## 12. 验证（要点）
1. 建表成功；2. 知识库入库/检索；3. 模式 A 出题贴素材；4. 含糊回答触发追问、详尽回答换题；5. 刷新续答恢复；6. 报告回灌知识库；7. 模式 B 无库通用出题；8. 跨会话不重复；9. 间隔重复推荐；10. 元数据标注与按岗过滤。

> 细节待补：完整验证步骤与命令。

---

## 13. 风险（要点）
| 风险 | 等级 | 应对 |
|------|------|------|
| Embedding 模型 id 不匹配账号 | 高 | config 化，上线前核对 |
| 追问被 KB 主导退化预设追问 | 中 | prompt 强制当前回答为主 |
| 参考答案缺【参考回答】标记 | 高 | service 强制包裹 + 单测 |
| 跨会话去重误伤经典题 | 中 | 仅 7d 硬去重，经典走间隔重复 |
| 元数据抽取不准 | 中 | 弱信号仅排序，缺失降级全库 |
| 决策 LLM 延迟叠加 | 中 | 同步可接受，过慢合并调用 |
| 报告回灌噪声累积 | 中 | source_type 区分，二期降权/审核 |

---

## 14. 分阶段落地
| 阶段 | 目标 | 交付 |
|------|------|------|
| P1 知识库 | 上传/入库/检索 + 报告自动回灌 | kb_* + embedding_service + kb_service |
| P2 出题 | LangGraph plan→ask→score；生成非取题；会话内去重 | ai_interview_service 基础 |
| P3 追问 | decide_followup 边 + 恢复；KB 为辅 | 追问闭环 |
| P4 去重+间隔重复 | asked_questions_history + 遗忘曲线 + 薄弱点雷达 | to C 成长感 |
| P5 收尾 | 语音追问二期；轻量评测 | 体验完整 |

每阶段独立交付价值，严格 P1→P5。

---

## 15. 待补细节清单（下一轮逐节填充）
- [ ] §2 Agent 论证对比 + LangGraph 节点实现
- [ ] §4 完整建表 SQL + ingest/retrieve 函数签名 + embedding 配置 + chunk 策略
- [ ] §5 出题/去重 prompt 结构 + 相似度判定
- [ ] §6 decide_followup / 追问 prompt + question_meta 维护
- [ ] §7（P4 展开）间隔重复算法 + 复习入口 + 雷达聚合 + asked_questions_history 建表
- [ ] §8 完整建表 SQL + config JSON schema + 迁移语句
- [ ] §9 各 service 函数签名 + router 请求/响应模型 + 配额接入
- [ ] §10 前端交互流程 + SSE/轮询 + 渲染细节
- [ ] §12 完整验证步骤与命令
