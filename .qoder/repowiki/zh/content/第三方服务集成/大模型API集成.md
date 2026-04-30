# 大模型API集成

<cite>
**本文档引用的文件**
- [backend/main.py](file://backend/main.py)
- [backend/config.py](file://backend/config.py)
- [backend/services/llm_service.py](file://backend/services/llm_service.py)
- [backend/routers/interview.py](file://backend/routers/interview.py)
- [backend/services/interview_service.py](file://backend/services/interview_service.py)
- [backend/utils/helpers.py](file://backend/utils/helpers.py)
- [backend/services/quota_service.py](file://backend/services/quota_service.py)
- [backend/services/constants.py](file://backend/services/constants.py)
- [backend/routers/tts.py](file://backend/routers/tts.py)
</cite>

## 目录
1. [简介](#简介)
2. [项目结构](#项目结构)
3. [核心组件](#核心组件)
4. [架构总览](#架构总览)
5. [详细组件分析](#详细组件分析)
6. [依赖关系分析](#依赖关系分析)
7. [性能考虑](#性能考虑)
8. [故障排查指南](#故障排查指南)
9. [结论](#结论)
10. [附录](#附录)

## 简介
本文件面向“大模型API集成”的综合文档，聚焦于以下三类大模型服务的配置与调用：
- 豆包大模型（Doubao）
- 通义千问（Qwen）
- DeepSeek-V3（通过火山方舟 Ark 访问）

文档覆盖内容包括：
- API 密钥管理、基础 URL 设置与模型选择策略
- 不同模型的特点、适用场景与性能差异
- 请求格式、响应处理与上下文管理
- 模型切换机制、负载均衡与缓存策略
- 成本控制、速率限制与错误处理
- API 监控、日志记录与性能优化建议

## 项目结构
后端采用 FastAPI 架构，路由集中在 routers 目录，业务逻辑分布在 services 目录，配置集中于 config.py，工具函数位于 utils。

```mermaid
graph TB
A["应用入口<br/>backend/main.py"] --> B["路由模块<br/>routers/*"]
B --> C["面试流程服务<br/>services/interview_service.py"]
B --> D["LLM 服务<br/>services/llm_service.py"]
B --> E["TTS 服务<br/>routers/tts.py"]
D --> F["配置中心<br/>config.py"]
C --> F
E --> F
D --> G["工具函数<br/>utils/helpers.py"]
B --> H["配额与权限<br/>services/quota_service.py"]
```

图表来源
- [backend/main.py:1-102](file://backend/main.py#L1-L102)
- [backend/routers/interview.py:1-632](file://backend/routers/interview.py#L1-L632)
- [backend/services/llm_service.py:1-190](file://backend/services/llm_service.py#L1-L190)
- [backend/services/interview_service.py:1-336](file://backend/services/interview_service.py#L1-L336)
- [backend/routers/tts.py:1-178](file://backend/routers/tts.py#L1-L178)
- [backend/config.py:1-71](file://backend/config.py#L1-L71)
- [backend/utils/helpers.py:1-175](file://backend/utils/helpers.py#L1-L175)
- [backend/services/quota_service.py:1-701](file://backend/services/quota_service.py#L1-L701)

章节来源
- [backend/main.py:1-102](file://backend/main.py#L1-L102)
- [backend/config.py:1-71](file://backend/config.py#L1-L71)

## 核心组件
- 配置中心（config.py）
  - 统一管理各平台 API 密钥、基础 URL、模型名称与默认参数
  - 包含豆包、通义千问、DeepSeek-V3 的密钥与基础地址
- LLM 服务（services/llm_service.py）
  - 提供调用豆包、通义千问、DeepSeek-V3 的同步与异步封装
  - 统一构建系统提示词与消息结构，保证输出 JSON 的一致性
- 面试流程服务（services/interview_service.py）
  - 负责音频上传、极速识别、ASR 任务提交与查询、记录持久化
  - 提供文本面试分析与对话格式化能力
- 路由层（routers/interview.py）
  - 对外暴露上传识别、分析、异步处理、记录管理等接口
  - 负责配额校验、错误处理与进度推送
- 工具函数（utils/helpers.py）
  - 提供从大模型响应中提取 JSON 的鲁棒方法，处理截断、引号、换行等问题
- 配额与权限（services/quota_service.py）
  - 实现 TTL 缓存、优先级扣减、会员周限额、导出/复制权限等
- TTS 路由（routers/tts.py）
  - 提供火山引擎 TTS 的直连与流式代理接口

章节来源
- [backend/services/llm_service.py:1-190](file://backend/services/llm_service.py#L1-L190)
- [backend/services/interview_service.py:1-336](file://backend/services/interview_service.py#L1-L336)
- [backend/routers/interview.py:1-632](file://backend/routers/interview.py#L1-L632)
- [backend/utils/helpers.py:1-175](file://backend/utils/helpers.py#L1-L175)
- [backend/services/quota_service.py:1-701](file://backend/services/quota_service.py#L1-L701)
- [backend/routers/tts.py:1-178](file://backend/routers/tts.py#L1-L178)

## 架构总览
整体流程分为“音频识别 + 内容分析”两条主线，结合配额与权限控制，最终生成面试复盘报告。

```mermaid
sequenceDiagram
participant Client as "客户端"
participant Router as "面试路由<br/>routers/interview.py"
participant TOS as "对象存储<br/>TOS(上传)"
participant ASR as "ASR识别<br/>services/interview_service.py"
participant LLM as "LLM服务<br/>services/llm_service.py"
participant DB as "数据库<br/>services/quota_service.py"
Client->>Router : "POST /api/upload_and_analyze_async"
Router->>DB : "校验配额/会员限制"
Router->>TOS : "上传压缩音频"
TOS-->>Router : "返回预签名URL"
Router->>ASR : "极速识别(一次请求)"
ASR-->>Router : "返回识别文本"
Router->>LLM : "构建分析Prompt并调用模型"
LLM-->>Router : "返回JSON分析结果"
Router->>DB : "保存记录/扣减配额"
Router-->>Client : "返回分析结果"
```

图表来源
- [backend/routers/interview.py:397-597](file://backend/routers/interview.py#L397-L597)
- [backend/services/interview_service.py:79-127](file://backend/services/interview_service.py#L79-L127)
- [backend/services/llm_service.py:81-162](file://backend/services/llm_service.py#L81-L162)
- [backend/services/quota_service.py:387-401](file://backend/services/quota_service.py#L387-L401)

## 详细组件分析

### 配置中心与密钥管理
- 环境变量加载
  - 通过 dotenv 加载密钥与配置，确保生产环境安全
- 平台配置
  - 豆包：基础 URL、模型名、API Key
  - 通义千问：基础 URL、模型名、API Key
  - DeepSeek-V3：通过豆包 Ark SDK 访问，复用相同 API Key
- 其他服务
  - 火山引擎 ASR/TOS/TTS 的 AppId、AccessKey、资源 ID 等

章节来源
- [backend/config.py:1-71](file://backend/config.py#L1-L71)

### LLM 服务与模型选择
- 客户端初始化
  - 豆包：OpenAI SDK 风格客户端（通过 Ark SDK）
  - 通义千问：OpenAI SDK 风格客户端
- 调用封装
  - call_doubao_llm / call_doubao_llm_async：调用豆包模型
  - call_deepseek_llm / call_deepseek_llm_async：调用 DeepSeek-V3（通过 Ark）
  - call_qwen_long：调用通义千问长文本模型
- Prompt 构建
  - build_analysis_prompt：统一构建“面试对话 + 背景 + 规则”的分析 Prompt
  - 固定系统提示词，要求输出严格 JSON，便于后续解析

```mermaid
classDiagram
class DoubaoClient {
+chat.completions.create(messages, temperature, max_tokens)
}
class QwenClient {
+chat.completions.create(messages, temperature, max_tokens)
}
class DeepSeekClient {
+chat.completions.create(messages, temperature, max_tokens)
}
class LLMService {
+call_doubao_llm(prompt)
+call_deepseek_llm(prompt)
+call_qwen_long(prompt)
+build_analysis_prompt(...)
}
LLMService --> DoubaoClient : "调用"
LLMService --> QwenClient : "调用"
LLMService --> DeepSeekClient : "调用"
```

图表来源
- [backend/services/llm_service.py:9-80](file://backend/services/llm_service.py#L9-L80)

章节来源
- [backend/services/llm_service.py:1-190](file://backend/services/llm_service.py#L1-L190)

### 面试流程与上下文管理
- 音频处理
  - 压缩：单声道、16kHz、64kbps MP3，降低带宽与成本
  - 上传：TOS 上传并生成预签名 URL
- ASR 识别
  - 极速版：一次请求返回结果，适合快速体验
  - 标准版：提交任务后轮询查询，适合高精度场景
- 上下文构建
  - 背景资料：简历、项目经历
  - 对话格式：面试官/候选人问答对
  - 规则约束：评分维度、输出 JSON 结构

```mermaid
flowchart TD
Start(["开始"]) --> Compress["压缩音频"]
Compress --> Upload["上传至TOS"]
Upload --> FastOrNormal{"选择识别模式"}
FastOrNormal --> |极速版| Fast["极速识别"]
FastOrNormal --> |标准版| Submit["提交任务"]
Submit --> Query["轮询查询"]
Fast --> BuildPrompt["构建分析Prompt"]
Query --> BuildPrompt
BuildPrompt --> CallLLM["调用LLM分析"]
CallLLM --> Parse["提取并解析JSON"]
Parse --> Save["保存记录/扣减配额"]
Save --> End(["结束"])
```

图表来源
- [backend/routers/interview.py:29-218](file://backend/routers/interview.py#L29-L218)
- [backend/services/interview_service.py:12-147](file://backend/services/interview_service.py#L12-L147)
- [backend/services/llm_service.py:81-162](file://backend/services/llm_service.py#L81-L162)

章节来源
- [backend/routers/interview.py:1-632](file://backend/routers/interview.py#L1-L632)
- [backend/services/interview_service.py:1-336](file://backend/services/interview_service.py#L1-L336)

### 响应处理与 JSON 解析
- 提取策略
  - 去除 Markdown 代码块、修正单引号、修复截断
  - 自动定位最外层大括号范围，提取有效 JSON 片段
- 安全解析
  - safe_json_loads：多轮修复与回退，避免解析失败导致流程中断

章节来源
- [backend/utils/helpers.py:1-175](file://backend/utils/helpers.py#L1-L175)
- [backend/services/llm_service.py:1-190](file://backend/services/llm_service.py#L1-L190)

### 模型切换机制与负载均衡
- 切换策略
  - 长文本场景优先使用 DeepSeek-V3（max_tokens 更高）
  - 短文本/快速体验使用豆包或通义千问
- 负载均衡
  - 当前实现为单实例调用；可通过部署多个实例并配合外部负载均衡器实现
  - 异步调用（run_in_executor）避免阻塞事件循环

章节来源
- [backend/services/llm_service.py:38-64](file://backend/services/llm_service.py#L38-L64)
- [backend/routers/interview.py:431-487](file://backend/routers/interview.py#L431-L487)

### 缓存策略
- TTL 缓存装饰器
  - 30 秒过期，减少重复查询数据库带来的压力
- 应用场景
  - 用户配额汇总、会员信息、配额项列表等高频读取数据

章节来源
- [backend/services/quota_service.py:9-34](file://backend/services/quota_service.py#L9-L34)
- [backend/services/quota_service.py:258-267](file://backend/services/quota_service.py#L258-L267)
- [backend/services/quota_service.py:597-701](file://backend/services/quota_service.py#L597-L701)

### 成本控制与速率限制
- 成本控制
  - 音频压缩显著降低带宽与存储成本
  - 配额体系限制使用频率与时长，防止滥用
- 速率限制
  - 外部服务（ASR/LLM）的限流策略由平台侧控制
  - 通过异步与缓存缓解瞬时高峰

章节来源
- [backend/routers/interview.py:29-59](file://backend/routers/interview.py#L29-L59)
- [backend/services/quota_service.py:161-203](file://backend/services/quota_service.py#L161-L203)

### 错误处理与监控
- 错误处理
  - HTTP 异常：统一抛出 4xx/5xx，携带明确错误信息
  - 外部服务异常：捕获并转换为 HTTP 异常
- 日志记录
  - 关键步骤打印 INFO/WARN/ERROR 级日志，便于排障
- 监控建议
  - 结合配额与使用日志统计成本与使用趋势
  - 在路由层埋点记录请求耗时、成功率与错误类型

章节来源
- [backend/routers/interview.py:149-176](file://backend/routers/interview.py#L149-L176)
- [backend/services/interview_service.py:46-55](file://backend/services/interview_service.py#L46-L55)
- [backend/services/llm_service.py:23-26](file://backend/services/llm_service.py#L23-L26)

## 依赖关系分析
- 组件耦合
  - 路由层依赖服务层；服务层依赖配置中心与工具函数
  - LLM 服务与 ASR 服务相互独立，通过路由层编排
- 外部依赖
  - 豆包 Ark SDK、通义千问 OpenAI SDK、火山引擎 ASR/TTS/TOS
- 循环依赖
  - 未发现循环导入；模块间职责清晰

```mermaid
graph LR
R["routers/interview.py"] --> S1["services/interview_service.py"]
R --> S2["services/llm_service.py"]
R --> S3["services/quota_service.py"]
S2 --> CFG["config.py"]
S1 --> CFG
S2 --> U["utils/helpers.py"]
```

图表来源
- [backend/routers/interview.py:1-632](file://backend/routers/interview.py#L1-L632)
- [backend/services/llm_service.py:1-190](file://backend/services/llm_service.py#L1-L190)
- [backend/services/interview_service.py:1-336](file://backend/services/interview_service.py#L1-L336)
- [backend/utils/helpers.py:1-175](file://backend/utils/helpers.py#L1-L175)
- [backend/config.py:1-71](file://backend/config.py#L1-L71)

章节来源
- [backend/routers/interview.py:1-632](file://backend/routers/interview.py#L1-L632)
- [backend/services/llm_service.py:1-190](file://backend/services/llm_service.py#L1-L190)
- [backend/services/interview_service.py:1-336](file://backend/services/interview_service.py#L1-L336)
- [backend/utils/helpers.py:1-175](file://backend/utils/helpers.py#L1-L175)
- [backend/config.py:1-71](file://backend/config.py#L1-L71)

## 性能考虑
- 异步执行
  - 使用 run_in_executor 将阻塞调用（外部 API）放入线程池，避免阻塞事件循环
- 缓存
  - TTL 缓存高频读取数据，降低数据库压力
- 压缩与预签名
  - 音频压缩与 TOS 预签名 URL 减少传输与等待时间
- Prompt 截断
  - 对超长对话进行前后文截断，控制输入长度，提高响应速度与稳定性

章节来源
- [backend/routers/interview.py:431-487](file://backend/routers/interview.py#L431-L487)
- [backend/services/quota_service.py:9-34](file://backend/services/quota_service.py#L9-L34)
- [backend/routers/interview.py:29-59](file://backend/routers/interview.py#L29-L59)
- [backend/services/llm_service.py:81-162](file://backend/services/llm_service.py#L81-L162)

## 故障排查指南
- 常见问题与定位
  - “客户端未初始化”：检查对应平台 API Key 是否正确加载
  - “识别失败/超时”：检查网络、TOS 上传状态与 ASR 状态码
  - “JSON 解析失败”：查看日志中原始响应，确认是否被截断或包含非 JSON 行
  - “配额不足”：检查用户配额与会员周限额
- 排查步骤
  - 查看路由层日志与异常栈
  - 核对 config.py 中的密钥与基础 URL
  - 验证外部服务状态与配额系统

章节来源
- [backend/services/llm_service.py:23-26](file://backend/services/llm_service.py#L23-L26)
- [backend/services/interview_service.py:46-55](file://backend/services/interview_service.py#L46-L55)
- [backend/utils/helpers.py:46-51](file://backend/utils/helpers.py#L46-L51)
- [backend/services/quota_service.py:387-401](file://backend/services/quota_service.py#L387-L401)

## 结论
本项目以清晰的模块划分实现了多平台大模型 API 的集成与编排，具备以下特点：
- 配置集中、密钥安全、易于扩展
- 面试流程自动化，支持异步与缓存优化
- 健壮的 JSON 解析与错误处理机制
- 通过配额与会员体系实现成本控制与权限管理

建议后续增强方向：
- 引入外部负载均衡与多实例部署
- 增加外部服务限流与熔断策略
- 完善指标埋点与告警体系

## 附录

### API 与模型对照表
- 豆包（Doubao）
  - 客户端：Ark SDK（OpenAI 风格）
  - 模型：doubao-seed-2-0-lite-260215
  - 调用：call_doubao_llm / call_doubao_llm_async
- 通义千问（Qwen）
  - 客户端：OpenAI SDK
  - 模型：qwen-long
  - 调用：call_qwen_long
- DeepSeek-V3
  - 客户端：通过 Ark SDK 访问
  - 模型：deepseek-v3-2-251201
  - 调用：call_deepseek_llm / call_deepseek_llm_async

章节来源
- [backend/config.py:30-42](file://backend/config.py#L30-L42)
- [backend/services/llm_service.py:9-80](file://backend/services/llm_service.py#L9-L80)