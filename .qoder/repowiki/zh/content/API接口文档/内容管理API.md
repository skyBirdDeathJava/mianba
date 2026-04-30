# 内容管理API

<cite>
**本文档引用的文件**
- [backend/main.py](file://backend/main.py)
- [backend/routers/favorite.py](file://backend/routers/favorite.py)
- [backend/routers/history.py](file://backend/routers/history.py)
- [backend/routers/mock.py](file://backend/routers/mock.py)
- [backend/routers/interview.py](file://backend/routers/interview.py)
- [backend/services/ocr_service.py](file://backend/services/ocr_service.py)
- [backend/services/favorite_service.py](file://backend/services/favorite_service.py)
- [backend/services/history_service.py](file://backend/services/history_service.py)
- [backend/services/mock_service.py](file://backend/services/mock_service.py)
- [backend/services/interview_service.py](file://backend/services/interview_service.py)
- [backend/services/quota_service.py](file://backend/services/quota_service.py)
- [backend/auth.py](file://backend/auth.py)
- [backend/config.py](file://backend/config.py)
- [backend/src/routes/recognize.py](file://backend/src/routes/recognize.py)
- [backend/src/routes/upload.py](file://backend/src/routes/upload.py)
</cite>

## 目录
1. [简介](#简介)
2. [项目结构](#项目结构)
3. [核心组件](#核心组件)
4. [架构概览](#架构概览)
5. [详细组件分析](#详细组件分析)
6. [依赖关系分析](#依赖关系分析)
7. [性能考虑](#性能考虑)
8. [故障排除指南](#故障排除指南)
9. [结论](#结论)

## 简介

面霸平台是一个基于FastAPI构建的面试内容管理平台，提供完整的面试复盘、模拟面试、收藏管理和历史记录功能。该平台集成了多种AI服务，包括语音识别、自然语言处理和内容分析，为用户提供智能化的面试辅助工具。

平台采用模块化设计，通过路由器（Routers）组织不同的业务功能，服务层（Services）封装具体的业务逻辑，确保代码的可维护性和可扩展性。

## 项目结构

```mermaid
graph TB
subgraph "应用入口"
Main[main.py]
end
subgraph "路由层"
Favorite[favorite.py]
History[history.py]
Mock[mock.py]
Interview[interview.py]
Recognize[recognize.py]
Upload[upload.py]
end
subgraph "服务层"
FavoriteSvc[favorite_service.py]
HistorySvc[history_service.py]
MockSvc[mock_service.py]
InterviewSvc[interview_service.py]
OCR[ocr_service.py]
Quota[quota_service.py]
end
subgraph "认证与配置"
Auth[auth.py]
Config[config.py]
end
Main --> Favorite
Main --> History
Main --> Mock
Main --> Interview
Main --> Recognize
Main --> Upload
Favorite --> FavoriteSvc
History --> HistorySvc
Mock --> MockSvc
Interview --> InterviewSvc
Recognize --> OCR
FavoriteSvc --> Quota
HistorySvc --> Quota
MockSvc --> Quota
InterviewSvc --> Quota
Auth --> Main
Config --> Main
```

**图表来源**
- [backend/main.py:1-102](file://backend/main.py#L1-L102)
- [backend/routers/favorite.py:1-27](file://backend/routers/favorite.py#L1-L27)
- [backend/routers/history.py:1-73](file://backend/routers/history.py#L1-L73)
- [backend/routers/mock.py:1-334](file://backend/routers/mock.py#L1-L334)
- [backend/routers/interview.py:1-632](file://backend/routers/interview.py#L1-L632)

**章节来源**
- [backend/main.py:1-102](file://backend/main.py#L1-L102)

## 核心组件

### 认证与授权系统

平台采用JWT（JSON Web Token）进行用户身份验证，支持Bearer Token认证模式。认证流程包括：

- Token解码和验证
- 用户信息查询
- 权限检查
- 可选用户模式支持

### 配额管理系统

实现了复杂的配额管理机制，支持：
- 会员计划配额
- 普通用户配额
- 优先级处理
- 过期时间管理
- 导出和复制权限控制

### OCR文本识别服务

集成了火山引擎的视觉服务，提供：
- 文本识别初始化
- 服务状态管理
- 错误处理机制

## 架构概览

```mermaid
sequenceDiagram
participant Client as 客户端
participant Auth as 认证服务
participant Router as 路由器
participant Service as 业务服务
participant DB as 数据库
participant AI as AI服务
Client->>Auth : Bearer Token
Auth->>Auth : 验证JWT
Auth-->>Client : 用户信息
Client->>Router : API请求
Router->>Service : 业务逻辑处理
Service->>DB : 数据操作
DB-->>Service : 查询结果
Service->>AI : 调用AI服务
AI-->>Service : AI结果
Service-->>Router : 处理结果
Router-->>Client : 响应数据
```

**图表来源**
- [backend/auth.py:40-69](file://backend/auth.py#L40-L69)
- [backend/routers/interview.py:66-218](file://backend/routers/interview.py#L66-L218)
- [backend/services/interview_service.py:79-127](file://backend/services/interview_service.py#L79-L127)

## 详细组件分析

### 收藏管理功能

收藏管理提供了完整的CRUD操作，支持按问答索引的精细化收藏。

#### API接口定义

| 接口 | 方法 | 路径 | 功能描述 |
|------|------|------|----------|
| 添加收藏 | POST | `/api/favorite/add` | 添加内容到收藏夹 |
| 删除收藏 | DELETE | `/api/favorite/remove` | 从收藏夹移除内容 |
| 获取收藏列表 | GET | `/api/favorite/list` | 获取用户收藏列表 |
| 检查收藏状态 | GET | `/api/favorite/check` | 检查是否已收藏 |

#### 收藏数据结构

```mermaid
classDiagram
class Favorite {
+string favorite_id
+string user_id
+string record_id
+number qa_index
+datetime created_at
}
class FavoriteService {
+add_favorite(user_id, record_id, qa_index) bool
+remove_favorite(user_id, record_id, qa_index) void
+get_favorites(user_id) array
+check_favorite(user_id, record_id, qa_index) bool
}
FavoriteService --> Favorite : 创建
```

**图表来源**
- [backend/services/favorite_service.py:6-62](file://backend/services/favorite_service.py#L6-L62)

#### 收藏操作流程

```mermaid
flowchart TD
Start([开始收藏操作]) --> Validate["验证用户身份"]
Validate --> CheckExist{"检查是否已收藏"}
CheckExist --> |是| ReturnFalse["返回已收藏提示"]
CheckExist --> |否| InsertDB["插入收藏记录"]
InsertDB --> GetRecord["获取面试记录信息"]
GetRecord --> FormatResult["格式化返回数据"]
FormatResult --> End([结束])
ReturnFalse --> End
```

**图表来源**
- [backend/routers/favorite.py:7-27](file://backend/routers/favorite.py#L7-L27)
- [backend/services/favorite_service.py:6-20](file://backend/services/favorite_service.py#L6-L20)

**章节来源**
- [backend/routers/favorite.py:1-27](file://backend/routers/favorite.py#L1-L27)
- [backend/services/favorite_service.py:1-62](file://backend/services/favorite_service.py#L1-L62)

### 历史记录管理

历史记录功能提供浏览历史的追踪和管理，支持分页查询和权限控制。

#### 历史记录API

| 接口 | 方法 | 路径 | 参数 | 功能描述 |
|------|------|------|------|----------|
| 添加浏览历史 | POST | `/api/history/add` | record_id | 更新浏览历史 |
| 获取浏览历史 | GET | `/api/history/browse` | limit=20 | 分页获取历史记录 |
| 清空历史记录 | DELETE | `/api/history/clear` | - | 清空用户历史记录 |
| 获取历史详情 | GET | `/api/history/{record_id}` | - | 获取特定记录详情 |

#### 历史记录数据模型

```mermaid
erDiagram
BROWSE_HISTORY {
string history_id PK
string user_id FK
string record_id FK
datetime viewed_at
}
INTERVIEW_RECORDS {
string record_id PK
string user_id FK
string audio_filename
number audio_duration
string tos_url
datetime created_at
datetime updated_at
}
BROWSE_HISTORY }o--|| INTERVIEW_RECORDS : 包含
```

**图表来源**
- [backend/services/history_service.py:6-44](file://backend/services/history_service.py#L6-L44)

#### 历史记录查询流程

```mermaid
sequenceDiagram
participant Client as 客户端
participant Router as 历史路由
participant Service as 历史服务
participant DB as 数据库
participant Record as 面试记录
Client->>Router : GET /api/history/browse?limit=20
Router->>Service : get_browse_history(user_id, 20)
Service->>DB : 查询浏览历史
DB-->>Service : 历史列表
Service->>Record : 获取面试记录详情
Record-->>Service : 记录信息
Service->>Service : 格式化数据
Service-->>Router : 历史记录列表
Router-->>Client : JSON响应
```

**图表来源**
- [backend/routers/history.py:30-38](file://backend/routers/history.py#L30-L38)
- [backend/services/history_service.py:20-39](file://backend/services/history_service.py#L20-L39)

**章节来源**
- [backend/routers/history.py:1-73](file://backend/routers/history.py#L1-L73)
- [backend/services/history_service.py:1-44](file://backend/services/history_service.py#L1-L44)

### OCR文本识别接口

平台提供了两种OCR识别方式：基于火山引擎的实时识别和基于本地文件的识别。

#### OCR识别API

| 接口 | 方法 | 路径 | 功能描述 |
|------|------|------|----------|
| 上传文件 | POST | `/upload` | 上传支持的音频/视频文件 |
| 语音识别 | GET | `/recognize` | 对指定文件进行语音识别 |

#### OCR服务配置

```mermaid
classDiagram
class OCRService {
+VisualService visual_service
+init_visual_service() void
+get_visual_service() VisualService
}
class RecognizeRoute {
+recognize(file_path) dict
+generate_signature() string
}
class UploadRoute {
+upload_file(file) dict
}
OCRService --> VisualService : 管理
RecognizeRoute --> OCRService : 使用
UploadRoute --> OCRService : 配置
```

**图表来源**
- [backend/services/ocr_service.py:1-18](file://backend/services/ocr_service.py#L1-L18)
- [backend/src/routes/recognize.py:39-99](file://backend/src/routes/recognize.py#L39-L99)

#### 识别精度和格式输出

OCR识别支持以下音频格式：
- MP3 (推荐)
- M4A
- AAC
- WAV

识别结果包含：
- `full_text`: 完整的识别文本
- `raw_text`: 带说话人标识的原始文本
- `utterances`: 详细的语音片段信息

**章节来源**
- [backend/services/ocr_service.py:1-18](file://backend/services/ocr_service.py#L1-L18)
- [backend/src/routes/recognize.py:1-112](file://backend/src/routes/recognize.py#L1-L112)
- [backend/src/routes/upload.py:1-38](file://backend/src/routes/upload.py#L1-L38)

### Mock面试功能

Mock面试是平台的核心功能之一，提供完整的模拟面试体验。

#### Mock面试API

| 接口 | 方法 | 路径 | 功能描述 |
|------|------|------|----------|
| 创建会话 | POST | `/api/mock/create` | 创建新的模拟面试会话 |
| 获取会话 | GET | `/api/mock/session/{session_id}` | 获取会话详情 |
| 下一题 | GET | `/api/mock/next_question/{session_id}` | 获取下一道题目 |
| 提交答案 | POST | `/api/mock/answer` | 提交用户答案 |
| 查看结果 | GET | `/api/mock/result/{session_id}` | 查看面试结果 |
| 完成并生成报告 | POST | `/api/mock/finish_with_audios` | 完成面试并生成报告 |
| 获取报告列表 | GET | `/api/mock/reports` | 获取用户报告列表 |
| 获取报告详情 | GET | `/api/mock/report/{report_id}` | 获取报告详情 |
| 上传视频 | POST | `/api/mock/upload_video` | 上传面试视频 |
| 获取视频URL | GET | `/api/mock/session_video/{session_id}` | 获取会话视频URL |

#### Mock面试流程图

```mermaid
flowchart TD
CreateSession[创建会话] --> NextQuestion[获取下一题]
NextQuestion --> SubmitAnswer[提交答案]
SubmitAnswer --> EvaluateAnswer[AI评分和反馈]
EvaluateAnswer --> CheckComplete{是否完成？}
CheckComplete --> |否| NextQuestion
CheckComplete --> |是| GenerateReport[生成报告]
GenerateReport --> SaveResponses[保存响应]
SaveResponses --> CompleteSession[完成会话]
CompleteSession --> GetResults[获取结果]
```

**图表来源**
- [backend/routers/mock.py:78-142](file://backend/routers/mock.py#L78-L142)
- [backend/services/mock_service.py:30-86](file://backend/services/mock_service.py#L30-L86)

#### Mock面试数据模型

```mermaid
erDiagram
MOCK_SESSIONS {
string session_id PK
string user_id FK
string record_id FK
string title
array questions
array optimized_answers
string status
number current_index
number total_score
datetime created_at
datetime updated_at
datetime completed_at
}
MOCK_RESPONSES {
string response_id PK
string session_id FK
number question_index
string user_answer
number ai_score
string ai_feedback
string optimized_reference
datetime created_at
}
MOCK_REPORTS {
string report_id PK
string user_id FK
string record_id FK
string title
array qa_pairs
number total_score
number max_score
array audio_urls
datetime created_at
}
MOCK_SESSIONS ||--o{ MOCK_RESPONSES : 包含
MOCK_SESSIONS ||--o{ MOCK_REPORTS : 生成
```

**图表来源**
- [backend/services/mock_service.py:30-122](file://backend/services/mock_service.py#L30-L122)

#### Mock面试评分机制

AI评分基于以下标准：
- **评分范围**: 0-10分
- **评分依据**: 优化参考答案 vs 用户实际回答
- **反馈长度**: 50字以内
- **评分算法**: 基于火山引擎豆包大模型的严格面试官角色

**章节来源**
- [backend/routers/mock.py:1-334](file://backend/routers/mock.py#L1-L334)
- [backend/services/mock_service.py:1-122](file://backend/services/mock_service.py#L1-L122)

### 面试记录管理

平台提供完整的面试记录管理功能，包括音频上传、语音识别、内容分析等。

#### 面试记录API

| 接口 | 方法 | 路径 | 功能描述 |
|------|------|------|----------|
| 上传并识别 | POST | `/api/upload_and_recognize` | 上传音频并进行ASR识别 |
| 异步上传分析 | POST | `/api/upload_and_analyze_async` | 异步处理音频并分析 |
| 文本分析 | POST | `/api/analyze_text` | 分析文本内容 |
| 分析对话 | POST | `/api/analyze` | 分析对话内容 |
| 获取记录列表 | GET | `/api/interview/list` | 获取面试记录列表 |
| 删除记录 | DELETE | `/api/interview/record/{record_id}` | 删除面试记录 |
| 提交反馈 | POST | `/api/feedback` | 提交问答反馈 |
| 用户反馈 | POST | `/api/user/feedback` | 用户反馈提交 |
| 公开反馈 | POST | `/api/feedback/public` | 公开反馈提交 |

#### 音频处理流程

```mermaid
sequenceDiagram
participant Client as 客户端
participant Router as 面试路由
participant Service as 面试服务
participant TOS as 火山TOS
participant ASR as 火山ASR
participant LLM as AI分析
Client->>Router : 上传音频文件
Router->>Service : 验证文件格式和大小
Service->>Service : 压缩音频文件
Service->>TOS : 上传压缩后的音频
TOS-->>Service : 返回对象键
Service->>ASR : 调用极速ASR识别
ASR-->>Service : 返回识别结果
Service->>LLM : 分析面试内容
LLM-->>Service : 返回分析结果
Service-->>Router : 保存记录
Router-->>Client : 返回结果
```

**图表来源**
- [backend/routers/interview.py:66-218](file://backend/routers/interview.py#L66-L218)
- [backend/services/interview_service.py:79-127](file://backend/services/interview_service.py#L79-L127)

#### 音频格式支持

支持的音频格式：
- **MP3**: 主推格式，质量最佳
- **M4A**: 需要特殊处理
- **AAC**: 标准格式
- **WAV**: 无损格式

音频压缩参数：
- **采样率**: 16kHz
- **声道**: 单声道
- **比特率**: 64kbps
- **格式**: MP3

**章节来源**
- [backend/routers/interview.py:1-632](file://backend/routers/interview.py#L1-L632)
- [backend/services/interview_service.py:1-336](file://backend/services/interview_service.py#L1-L336)

## 依赖关系分析

```mermaid
graph TB
subgraph "外部服务"
VolcASR[火山ASR]
VolcTOS[火山TOS]
Doubao[豆包大模型]
DeepSeek[通义千问]
end
subgraph "内部模块"
Auth[认证模块]
Quota[配额模块]
DB[(MySQL数据库)]
end
subgraph "业务模块"
Favorite[收藏模块]
History[历史模块]
Mock[Mock面试模块]
Interview[面试记录模块]
OCR[OCR识别模块]
end
Favorite --> Quota
History --> Quota
Mock --> Quota
Interview --> Quota
Favorite --> DB
History --> DB
Mock --> DB
Interview --> DB
OCR --> VolcASR
OCR --> VolcTOS
Auth --> DB
Quota --> DB
Interview --> Doubao
Interview --> DeepSeek
Mock --> Doubao
```

**图表来源**
- [backend/config.py:11-46](file://backend/config.py#L11-L46)
- [backend/services/quota_service.py:1-701](file://backend/services/quota_service.py#L1-L701)

### 数据库表结构

```mermaid
erDiagram
USERS {
string user_id PK
string username
string email
datetime created_at
datetime updated_at
}
FAVORITES {
string favorite_id PK
string user_id FK
string record_id FK
number qa_index
datetime created_at
}
BROWSE_HISTORY {
string history_id PK
string user_id FK
string record_id FK
datetime viewed_at
}
INTERVIEW_RECORDS {
string record_id PK
string user_id FK
string audio_filename
number audio_duration
string tos_url
string asr_task_id
text raw_text
text full_text
json speaker_roles
json qa_pairs
string status
boolean can_export
boolean can_copy
string benefit_type
datetime created_at
datetime updated_at
}
MOCK_SESSIONS {
string session_id PK
string user_id FK
string record_id FK
string title
json questions
json optimized_answers
string status
number current_index
number total_score
datetime created_at
datetime updated_at
datetime completed_at
}
MOCK_RESPONSES {
string response_id PK
string session_id FK
number question_index
text user_answer
number ai_score
text ai_feedback
text optimized_reference
datetime created_at
}
MOCK_REPORTS {
string report_id PK
string user_id FK
string record_id FK
string title
json qa_pairs
number total_score
number max_score
json audio_urls
datetime created_at
}
USERS ||--o{ FAVORITES : 收藏
USERS ||--o{ BROWSE_HISTORY : 浏览
USERS ||--o{ INTERVIEW_RECORDS : 创建
USERS ||--o{ MOCK_SESSIONS : 参与
INTERVIEW_RECORDS ||--o{ MOCK_SESSIONS : 基础
MOCK_SESSIONS ||--o{ MOCK_RESPONSES : 产生
MOCK_SESSIONS ||--o{ MOCK_REPORTS : 生成
```

**图表来源**
- [backend/services/favorite_service.py:6-62](file://backend/services/favorite_service.py#L6-L62)
- [backend/services/history_service.py:6-44](file://backend/services/history_service.py#L6-L44)
- [backend/services/interview_service.py:149-175](file://backend/services/interview_service.py#L149-L175)
- [backend/services/mock_service.py:30-86](file://backend/services/mock_service.py#L30-L86)

**章节来源**
- [backend/services/favorite_service.py:1-62](file://backend/services/favorite_service.py#L1-L62)
- [backend/services/history_service.py:1-44](file://backend/services/history_service.py#L1-L44)
- [backend/services/interview_service.py:1-336](file://backend/services/interview_service.py#L1-L336)
- [backend/services/mock_service.py:1-122](file://backend/services/mock_service.py#L1-L122)

## 性能考虑

### 缓存策略

平台实现了多层缓存机制：
- **TTL缓存**: 30秒过期的简单缓存装饰器
- **配额缓存**: 用户配额的智能缓存
- **会员状态缓存**: 会员状态的短期缓存

### 异步处理

- **后台任务**: 使用`asyncio`处理长时间运行的任务
- **SSE推送**: 实时进度通知
- **文件流式处理**: 避免内存溢出

### 资源管理

- **连接池**: 数据库连接的高效管理
- **临时文件清理**: 自动清理临时文件
- **内存监控**: 大文件处理的内存优化

## 故障排除指南

### 常见错误及解决方案

| 错误类型 | 错误码 | 描述 | 解决方案 |
|----------|--------|------|----------|
| 认证失败 | 401 | 未登录或Token无效 | 检查Bearer Token格式 |
| 权限不足 | 402 | 配额不足或余额不足 | 购买套餐或升级会员 |
| 资源不存在 | 404 | 请求的资源不存在 | 验证record_id或session_id |
| 参数错误 | 400 | 请求参数不正确 | 检查请求格式和必需字段 |
| 服务器错误 | 500 | 服务器内部错误 | 查看日志并重试 |

### 日志记录

平台提供详细的日志记录：
- **请求日志**: 所有API请求的详细信息
- **错误日志**: 异常和错误的完整堆栈跟踪
- **性能日志**: 关键操作的执行时间和资源使用情况

### 监控指标

建议监控的关键指标：
- **请求成功率**: API调用的成功率
- **响应时间**: 各个接口的平均响应时间
- **错误率**: 各类错误的发生频率
- **资源使用**: CPU、内存、磁盘空间使用情况

**章节来源**
- [backend/auth.py:40-69](file://backend/auth.py#L40-L69)
- [backend/services/quota_service.py:9-34](file://backend/services/quota_service.py#L9-L34)

## 结论

面霸平台的内容管理API提供了完整的面试内容管理解决方案，具有以下特点：

### 技术优势
- **模块化设计**: 清晰的分层架构，便于维护和扩展
- **AI集成**: 深度集成多种AI服务，提供智能化功能
- **权限控制**: 完善的用户权限和配额管理
- **性能优化**: 异步处理和缓存机制确保高性能

### 功能完整性
- **内容管理**: 收藏、历史记录、Mock面试的完整生命周期管理
- **多媒体处理**: 支持多种音频格式的处理和分析
- **数据分析**: 基于AI的面试内容分析和评分
- **用户体验**: 流畅的交互和实时反馈机制

### 安全保障
- **数据加密**: 敏感数据的加密存储和传输
- **权限验证**: 多层次的用户身份验证
- **访问控制**: 细粒度的资源访问权限控制
- **审计日志**: 完整的操作记录和审计跟踪

平台为用户提供了一个功能丰富、性能优异、安全可靠的面试内容管理解决方案，能够满足不同用户的需求和使用场景。