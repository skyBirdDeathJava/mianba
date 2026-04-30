# 面试分析API

<cite>
**本文档引用的文件**
- [backend/main.py](file://backend/main.py)
- [backend/routers/interview.py](file://backend/routers/interview.py)
- [backend/services/interview_service.py](file://backend/services/interview_service.py)
- [backend/services/llm_service.py](file://backend/services/llm_service.py)
- [backend/services/tos_service.py](file://backend/services/tos_service.py)
- [backend/services/quota_service.py](file://backend/services/quota_service.py)
- [backend/services/background_service.py](file://backend/services/background_service.py)
- [backend/utils/helpers.py](file://backend/utils/helpers.py)
- [backend/models.py](file://backend/models.py)
- [backend/config.py](file://backend/config.py)
- [backend/services/task_manager.py](file://backend/services/task_manager.py)
- [backend/src/routes/upload.py](file://backend/src/routes/upload.py)
- [backend/src/routes/recognize.py](file://backend/src/routes/recognize.py)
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
本接口文档面向“面霸平台”的面试分析能力，覆盖从音频文件上传、语音识别（ASR）、AI分析、结果查询与导出的完整链路。文档详细说明：
- 面试录音上传流程、格式要求、识别参数与压缩策略
- 面试记录的创建、状态跟踪、结果获取与下载
- AI分析的提示工程、算法调用、结果格式与质量评估标准
- 错误处理机制（文件格式不支持、识别失败、分析超时等）
- 性能优化建议与批量处理能力说明

## 项目结构
后端采用FastAPI框架，路由集中在routers目录，业务逻辑分布在services目录，配置与工具函数位于config.py与utils目录。面试分析API主要由以下模块协作完成：
- 路由层：/api/upload_and_recognize、/api/analyze、/api/analyze_text、/api/upload_and_analyze_async、/api/analyze_async、/api/interview/list、/api/interview/record/{record_id}、/api/feedback
- 服务层：语音识别（interview_service）、对象存储（tos_service）、配额与权限（quota_service）、背景资料（background_service）、LLM分析（llm_service）、任务管理（task_manager）、JSON解析（helpers）
- 配置层：火山引擎ASR、TOS、大模型API密钥与端点
- 数据模型：AnalyzeRequest、AnalyzeTextRequest

```mermaid
graph TB
Client["客户端"] --> API["FastAPI 应用<br/>backend/main.py"]
API --> Router["面试分析路由<br/>backend/routers/interview.py"]
Router --> ISvc["语音识别服务<br/>backend/services/interview_service.py"]
Router --> LLM["LLM分析服务<br/>backend/services/llm_service.py"]
Router --> TOS["对象存储服务<br/>backend/services/tos_service.py"]
Router --> Quota["配额与权限服务<br/>backend/services/quota_service.py"]
Router --> BG["背景资料服务<br/>backend/services/background_service.py"]
Router --> TM["任务管理器<br/>backend/services/task_manager.py"]
Router --> Helper["JSON解析工具<br/>backend/utils/helpers.py"]
Router --> Cfg["配置<br/>backend/config.py"]
```

**图表来源**
- [backend/main.py:1-102](file://backend/main.py#L1-L102)
- [backend/routers/interview.py:1-632](file://backend/routers/interview.py#L1-L632)

**章节来源**
- [backend/main.py:1-102](file://backend/main.py#L1-L102)
- [backend/routers/interview.py:1-632](file://backend/routers/interview.py#L1-L632)

## 核心组件
- 音频上传与识别
  - 支持格式：MP3、M4A、AAC、WAV
  - 上传后压缩为单声道、16kHz、64kbps MP3，提升识别效率与网络传输性能
  - 通过火山引擎“大模型极速版”ASR一次性返回识别结果
- AI分析
  - 基于豆包/DeepSeek等大模型，构建结构化提示词，输出标准化JSON
  - 结果包含说话人角色、问答对、评分与优化建议、总结
- 记录管理
  - 创建/查询/删除面试记录；支持导出与复制权限
- 异步处理
  - 提交任务后通过SSE推送进度，支持后台异步处理与分析
- 权限与配额
  - 基于用户等级与套餐的复盘次数与录音时长限制

**章节来源**
- [backend/routers/interview.py:66-218](file://backend/routers/interview.py#L66-L218)
- [backend/services/interview_service.py:79-127](file://backend/services/interview_service.py#L79-L127)
- [backend/services/llm_service.py:81-162](file://backend/services/llm_service.py#L81-L162)
- [backend/services/quota_service.py:392-470](file://backend/services/quota_service.py#L392-L470)

## 架构总览
面试分析API的端到端流程如下：

```mermaid
sequenceDiagram
participant Client as "客户端"
participant API as "面试分析路由<br/>/api/upload_and_recognize"
participant FS as "文件系统/临时目录"
participant TOS as "对象存储服务<br/>TOS"
participant ASR as "语音识别服务<br/>火山引擎极速版"
participant LLM as "LLM分析服务"
participant DB as "数据库"
Client->>API : "POST /api/upload_and_recognize"
API->>FS : "保存临时文件"
API->>API : "压缩音频单声道16kHz64kbps"
API->>TOS : "上传压缩后音频"
TOS-->>API : "返回预签名URL"
API->>ASR : "极速版ASR识别"
ASR-->>API : "返回full_text/raw_text"
API->>DB : "保存面试记录"
API-->>Client : "返回识别结果+record_id"
```

**图表来源**
- [backend/routers/interview.py:66-218](file://backend/routers/interview.py#L66-L218)
- [backend/services/interview_service.py:79-127](file://backend/services/interview_service.py#L79-L127)
- [backend/services/tos_service.py:7-47](file://backend/services/tos_service.py#L7-L47)

## 详细组件分析

### 1) 音频上传与识别
- 支持格式与校验
  - 仅允许MP3、M4A、AAC、WAV
  - 上传采用流式写入，避免内存溢出
- 音频时长检测（多方法回退）
  - ffprobe → mutagen（MP4/通用）→ ffmpeg兜底
- 压缩策略
  - 单声道、16kHz、64kbps MP3，显著降低体积与带宽
- 上传与签名
  - 上传至TOS，生成预签名URL供ASR调用
- 识别调用
  - 调用“大模型极速版”ASR，一次性返回结果，减少轮询成本

```mermaid
flowchart TD
Start(["开始"]) --> CheckFmt["校验文件格式"]
CheckFmt --> |不支持| ErrFmt["返回400：格式不支持"]
CheckFmt --> |支持| SaveTmp["流式保存临时文件"]
SaveTmp --> DetectDur["检测音频时长多方法回退"]
DetectDur --> |失败| ErrDur["返回400：无法获取时长"]
DetectDur --> Compress["压缩为单声道16kHz64kbps MP3"]
Compress --> UploadTOS["上传至TOS并生成预签名URL"]
UploadTOS --> |失败| ErrUpload["返回500：上传失败"]
UploadTOS --> ASR["调用极速版ASR"]
ASR --> |失败| ErrASR["返回500：识别失败"]
ASR --> SaveRecord["保存面试记录"]
SaveRecord --> Done(["结束"])
```

**图表来源**
- [backend/routers/interview.py:66-218](file://backend/routers/interview.py#L66-L218)
- [backend/services/interview_service.py:79-127](file://backend/services/interview_service.py#L79-L127)
- [backend/services/tos_service.py:7-47](file://backend/services/tos_service.py#L7-L47)

**章节来源**
- [backend/routers/interview.py:66-218](file://backend/routers/interview.py#L66-L218)
- [backend/services/interview_service.py:79-127](file://backend/services/interview_service.py#L79-L127)
- [backend/services/tos_service.py:7-47](file://backend/services/tos_service.py#L7-L47)

### 2) AI分析与结果格式
- 提示工程
  - 规则明确：识别说话人角色、提取问答对、评分（准确性35%+完整性30%+逻辑性20%+表达性15%）、专家优化建议
  - 输出JSON包含speaker_roles、qa_pairs、summary
- 模型调用
  - 豆包/DeepSeek模型，温度0.1，最大token根据场景选择
- 结果解析
  - 从LLM响应中提取JSON字符串并安全解析，支持修复截断与引号问题

```mermaid
sequenceDiagram
participant API as "分析路由"
participant BG as "背景资料服务"
participant LLM as "LLM分析服务"
participant Helper as "JSON解析工具"
participant DB as "数据库"
API->>BG : "获取用户简历/项目/补充背景"
API->>LLM : "构建提示词并调用模型"
LLM-->>API : "返回文本含JSON"
API->>Helper : "提取并解析JSON"
Helper-->>API : "返回结构化结果"
API->>DB : "保存分析结果可选更新记录"
API-->>Client : "返回分析结果+record_id"
```

**图表来源**
- [backend/routers/interview.py:220-338](file://backend/routers/interview.py#L220-L338)
- [backend/services/llm_service.py:81-162](file://backend/services/llm_service.py#L81-L162)
- [backend/utils/helpers.py:4-105](file://backend/utils/helpers.py#L4-L105)

**章节来源**
- [backend/routers/interview.py:220-338](file://backend/routers/interview.py#L220-L338)
- [backend/services/llm_service.py:81-162](file://backend/services/llm_service.py#L81-L162)
- [backend/utils/helpers.py:4-105](file://backend/utils/helpers.py#L4-L105)

### 3) 异步处理与进度推送
- 任务创建
  - 提交任务后立即返回task_id
- 进度推送
  - 通过SSE向客户端推送进度与阶段性结果
- 后台任务
  - 包含压缩、上传、识别、分析、保存等步骤
  - 支持错误回退与清理临时文件

```mermaid
sequenceDiagram
participant Client as "客户端"
participant API as "异步路由"
participant TM as "任务管理器"
participant BG as "背景资料服务"
participant LLM as "LLM分析服务"
participant DB as "数据库"
Client->>API : "POST /api/analyze_async 或 /api/upload_and_analyze_async"
API->>TM : "create_task()"
TM-->>API : "返回task_id"
API->>TM : "publish_progress(5%, '文件已接收...')"
API->>BG : "获取背景资料"
API->>LLM : "调用异步LLM"
LLM-->>API : "返回分析结果"
API->>DB : "保存分析结果"
API->>TM : "publish_progress(100%, '分析完成！', result)"
TM-->>Client : "SSE推送进度/结果"
```

**图表来源**
- [backend/routers/interview.py:397-596](file://backend/routers/interview.py#L397-L596)
- [backend/services/task_manager.py:12-111](file://backend/services/task_manager.py#L12-L111)

**章节来源**
- [backend/routers/interview.py:397-596](file://backend/routers/interview.py#L397-L596)
- [backend/services/task_manager.py:12-111](file://backend/services/task_manager.py#L12-L111)

### 4) 面试记录管理
- 列表查询
  - 仅返回问答对数量大于0且按创建时间倒序
- 删除记录
  - 同时清理收藏、历史、反馈等关联数据
- 反馈收集
  - 对特定问答对提交“有用/无用”反馈

```mermaid
flowchart TD
List["GET /api/interview/list"] --> Query["查询用户面试记录"]
Query --> Filter["过滤QA对数量>0"]
Filter --> Sort["按创建时间倒序"]
Sort --> ReturnList["返回记录列表"]
Delete["DELETE /api/interview/record/{record_id}"] --> Verify["校验记录归属"]
Verify --> |不存在| Err404["返回404"]
Verify --> |存在| Clean["删除记录及相关数据"]
Clean --> Ok["返回删除成功"]
```

**图表来源**
- [backend/routers/interview.py:270-345](file://backend/routers/interview.py#L270-L345)
- [backend/services/interview_service.py:222-324](file://backend/services/interview_service.py#L222-L324)

**章节来源**
- [backend/routers/interview.py:270-345](file://backend/routers/interview.py#L270-L345)
- [backend/services/interview_service.py:222-324](file://backend/services/interview_service.py#L222-L324)

### 5) 权限与配额控制
- 复盘配额
  - 按用户等级（premium/basic）与套餐项扣减
  - 支持按周/过期时间优先级扣减
- 录音时长限制
  - premium用户可设置最大时长，basic默认30分钟/次
- 导出与复制权限
  - premium用户可导出报告、无水印、可全文复制

```mermaid
flowchart TD
Start(["开始分析"]) --> CheckQuota["检查复盘配额"]
CheckQuota --> |无配额| Err402["返回402：无可用复盘包"]
CheckQuota --> GetLevel["获取用户等级与套餐"]
GetLevel --> Deduct["扣减配额并返回等级"]
Deduct --> ApplyPerm["应用导出/复制权限"]
ApplyPerm --> Proceed["继续分析"]
```

**图表来源**
- [backend/services/quota_service.py:392-470](file://backend/services/quota_service.py#L392-L470)

**章节来源**
- [backend/services/quota_service.py:392-470](file://backend/services/quota_service.py#L392-L470)

## 依赖关系分析
- 组件耦合
  - 路由层依赖服务层（ASR、LLM、TOS、配额、背景、任务管理）
  - 服务层依赖配置与工具函数
- 外部依赖
  - 火山引擎ASR（标准版与极速版）、TOS对象存储、第三方大模型（豆包/DeepSeek）
- 潜在风险
  - ffmpeg/ffprobe不可用时影响音频压缩与时长检测
  - LLM解析失败时需依赖JSON修复工具

```mermaid
graph LR
Router["面试分析路由"] --> ISvc["语音识别服务"]
Router --> LLM["LLM分析服务"]
Router --> TOS["对象存储服务"]
Router --> Quota["配额服务"]
Router --> BG["背景资料服务"]
Router --> TM["任务管理器"]
Router --> Helper["JSON解析工具"]
ISvc --> Cfg["配置"]
LLM --> Cfg
TOS --> Cfg
```

**图表来源**
- [backend/routers/interview.py:1-632](file://backend/routers/interview.py#L1-L632)
- [backend/services/interview_service.py:1-336](file://backend/services/interview_service.py#L1-L336)
- [backend/services/llm_service.py:1-190](file://backend/services/llm_service.py#L1-L190)
- [backend/services/tos_service.py:1-47](file://backend/services/tos_service.py#L1-L47)
- [backend/services/quota_service.py:1-701](file://backend/services/quota_service.py#L1-L701)
- [backend/services/background_service.py:1-81](file://backend/services/background_service.py#L1-L81)
- [backend/utils/helpers.py:1-175](file://backend/utils/helpers.py#L1-L175)
- [backend/config.py:1-71](file://backend/config.py#L1-L71)

**章节来源**
- [backend/routers/interview.py:1-632](file://backend/routers/interview.py#L1-L632)
- [backend/services/interview_service.py:1-336](file://backend/services/interview_service.py#L1-L336)
- [backend/services/llm_service.py:1-190](file://backend/services/llm_service.py#L1-L190)
- [backend/services/tos_service.py:1-47](file://backend/services/tos_service.py#L1-L47)
- [backend/services/quota_service.py:1-701](file://backend/services/quota_service.py#L1-L701)
- [backend/services/background_service.py:1-81](file://backend/services/background_service.py#L1-L81)
- [backend/utils/helpers.py:1-175](file://backend/utils/helpers.py#L1-L175)
- [backend/config.py:1-71](file://backend/config.py#L1-L71)

## 性能考虑
- 音频压缩
  - 单声道、16kHz、64kbps MP3显著降低体积与带宽，提升识别速度与稳定性
- 异步处理
  - 异步上传与分析，SSE推送进度，避免长时间阻塞
- 缓存与优先级
  - 配额查询使用TTL缓存，扣减按优先级与过期时间排序，减少冲突
- 大文本截断
  - 对超长对话进行前后文截断，控制LLM输入长度，提高稳定性

[本节为通用性能建议，不直接分析具体文件]

## 故障排查指南
- 文件格式不支持
  - 现象：返回400错误
  - 处理：确保上传MP3/M4A/AAC/WAV之一
- 无法获取音频时长
  - 现象：ffprobe/mutagen/ffmpeg均失败
  - 处理：检查ffmpeg/ffprobe安装与PATH；或手动提供时长限制
- 上传失败
  - 现象：返回500错误
  - 处理：检查TOS配置与鉴权；确认网络连通性
- 识别失败
  - 现象：返回500错误
  - 处理：检查火山引擎ASR配置与资源ID；确认URL有效性
- 分析超时或JSON解析失败
  - 现象：返回500错误或解析失败
  - 处理：缩短输入文本；启用JSON修复工具；检查模型可用性
- 无可用复盘包
  - 现象：返回402错误
  - 处理：购买套餐或升级会员；检查配额与等级

**章节来源**
- [backend/routers/interview.py:66-218](file://backend/routers/interview.py#L66-L218)
- [backend/services/interview_service.py:79-127](file://backend/services/interview_service.py#L79-L127)
- [backend/services/quota_service.py:392-470](file://backend/services/quota_service.py#L392-L470)
- [backend/utils/helpers.py:4-105](file://backend/utils/helpers.py#L4-L105)

## 结论
面试分析API通过“上传→压缩→识别→分析→记录”的流水线，实现了从录音到复盘报告的自动化闭环。其关键优势在于：
- 高效的音频压缩与极速ASR，显著降低延迟
- 结构化的提示工程与JSON解析，保证结果一致性
- 异步任务与SSE进度推送，改善用户体验
- 基于等级与套餐的配额体系，支撑商业化运营

[本节为总结性内容，不直接分析具体文件]

## 附录

### A. 接口定义与参数说明
- 上传并识别
  - 方法：POST
  - 路径：/api/upload_and_recognize
  - 参数：multipart/form-data，字段file（音频文件）
  - 返回：识别结果（full_text/raw_text）与record_id
- 异步上传并分析
  - 方法：POST
  - 路径：/api/upload_and_analyze_async
  - 参数：multipart/form-data，字段file；extra_context（可选）
  - 返回：task_id
- 分析（文本）
  - 方法：POST
  - 路径：/api/analyze_text
  - 请求体：AnalyzeTextRequest（qa_pairs、extra_context、record_id、title）
  - 返回：分析结果（包含speaker_roles、qa_pairs、summary）与record_id
- 分析（对话）
  - 方法：POST
  - 路径：/api/analyze
  - 请求体：AnalyzeRequest（dialogue_text、record_id、extra_context）
  - 返回：分析结果与record_id
- 异步分析
  - 方法：POST
  - 路径：/api/analyze_async
  - 请求体：AnalyzeRequest
  - 返回：task_id
- 查询记录列表
  - 方法：GET
  - 路径：/api/interview/list
  - 参数：limit（可选，默认10）
  - 返回：records（仅包含QA对数量>0的记录）
- 删除记录
  - 方法：DELETE
  - 路径：/api/interview/record/{record_id}
  - 返回：删除成功消息
- 提交反馈
  - 方法：POST
  - 路径：/api/feedback
  - 请求体：FeedbackRequest（record_id、qa_index、useful）

**章节来源**
- [backend/routers/interview.py:66-345](file://backend/routers/interview.py#L66-L345)
- [backend/models.py:35-50](file://backend/models.py#L35-L50)

### B. 数据模型
- AnalyzeRequest
  - 字段：dialogue_text、record_id（可选）、extra_context（可选）
- AnalyzeTextRequest
  - 字段：qa_pairs（数组）、extra_context、record_id（可选）、title（可选）

**章节来源**
- [backend/models.py:35-50](file://backend/models.py#L35-L50)

### C. 配置项
- 火山引擎ASR（标准版/极速版）、TOS、大模型（豆包/通义/DeepSeek）密钥与端点
- 临时目录、支付与短信服务配置

**章节来源**
- [backend/config.py:11-71](file://backend/config.py#L11-L71)

### D. 旧版上传与识别（兼容）
- 上传接口：/upload（保存到本地临时目录）
- 识别接口：/recognize（基于火山引擎API v2，需签名）

**章节来源**
- [backend/src/routes/upload.py:18-38](file://backend/src/routes/upload.py#L18-L38)
- [backend/src/routes/recognize.py:101-112](file://backend/src/routes/recognize.py#L101-L112)