# ADR-0003：检索采用 hybrid 召回 + rerank 两段式

- 状态：已采纳
- 日期：2026-06-24

## 背景
出题/追问需要从候选人知识库精准取到相关经历。纯向量召回对中文、专有名词、缩写（如"K8s"vs"Kubernetes"）常漏召，单段召回精度不够。

## 候选方案
1. **纯向量（dense）召回**：语义好，但漏专名/关键词、Top-k 噪声多。
2. **纯关键词（BM25/sparse）**：精确匹配好，但无语义泛化。
3. **hybrid 召回 + rerank 两段式**：dense + sparse 各召回 top-50，RRF 融合，再用 cross-encoder rerank 精排到 top-6。

## 决策
选 **方案 3**：DashScope `text-embedding-v3`（dense）+ BM25（sparse）→ RRF 融合 →`gte-rerank`精排。父子分块：检索用小块、喂 LLM 用父块。

## 取舍与后果
- 正面：召回率与精度同时提升；中文/专名更稳；rerank 显著改善 top-n 相关性——可在 `evals/` 用 recall@k 量化（预期纯向量→hybrid+rerank 有明显提升）。
- 负面：每次检索多一次 rerank 调用（延迟+成本）→ 仅对融合后 top-k 精排控制开销；多一套 BM25 索引维护。
- 退路：rerank 失败降级为纯融合结果；sparse 可用 Milvus 内置或 ES。
