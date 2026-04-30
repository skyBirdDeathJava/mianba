# 系统状态API

<cite>
**本文档引用的文件**
- [backend/main.py](file://backend/main.py)
- [backend/routers/sign.py](file://backend/routers/sign.py)
- [backend/routers/tts.py](file://backend/routers/tts.py)
- [backend/routers/exchange.py](file://backend/routers/exchange.py)
- [backend/routers/feedback.py](file://backend/routers/feedback.py)
- [backend/auth.py](file://backend/auth.py)
- [backend/services/sign_service.py](file://backend/services/sign_service.py)
- [backend/services/exchange_service.py](file://backend/services/exchange_service.py)
- [backend/services/user_service.py](file://backend/services/user_service.py)
- [backend/services/quota_service.py](file://backend/services/quota_service.py)
- [backend/database.py](file://backend/database.py)
- [backend/db_operations.py](file://backend/db_operations.py)
- [backend/config.py](file://backend/config.py)
- [backend/migrations/schema.sql](file://backend/migrations/schema.sql)
</cite>

## 目录
1. [简介](#简介)
2. [项目结构](#项目结构)
3. [核心组件](#核心组件)
4. [架构概览](#架构概览)
5. [详细组件分析](#详细组件分析)
6. [依赖分析](#依赖分析)
7. [性能考虑](#性能考虑)
8. [故障排除指南](#故障排除指南)
9. [结论](#结论)
10. [附录](#附录)

## 简介
本文件为面霸平台的系统状态API接口文档，覆盖签到功能、TTS语音合成、积分兑换和意见反馈等辅助功能接口。文档详细说明各API的业务逻辑、参数验证、响应格式、权限要求、调用频率限制以及错误处理机制，并提供完整的使用示例与集成指南。同时包含系统健康监控接口、维护期间的降级策略与故障转移方案。

## 项目结构
后端采用FastAPI框架，路由集中在`backend/routers`目录，业务逻辑在`backend/services`目录，数据库操作封装在`backend/database.py`和`backend/db_operations.py`中，配置信息位于`backend/config.py`，数据库表结构定义在`backend/migrations/schema.sql`中。

```mermaid
graph TB
subgraph "应用入口"
MAIN["backend/main.py<br/>应用启动与路由注册"]
end
subgraph "认证与鉴权"
AUTH["backend/auth.py<br/>JWT令牌解析与用户校验"]
end
subgraph "路由层"
SIGN["backend/routers/sign.py<br/>签到接口"]
TTS["backend/routers/tts.py<br/>TTS语音合成接口"]
EXCHANGE["backend/routers/exchange.py<br/>积分兑换接口"]
FEEDBACK["backend/routers/feedback.py<br/>意见反馈接口"]
end
subgraph "服务层"
SIGN_SVC["backend/services/sign_service.py<br/>签到服务"]
EXCHANGE_SVC["backend/services/exchange_service.py<br/>兑换服务"]
QUOTA_SVC["backend/services/quota_service.py<br/>配额服务"]
USER_SVC["backend/services/user_service.py<br/>用户信息服务"]
end
subgraph "数据访问层"
DB["backend/database.py<br/>数据库连接与上下文"]
DBOPS["backend/db_operations.py<br/>数据库操作封装"]
SCHEMA["backend/migrations/schema.sql<br/>数据库表结构"]
end
MAIN --> SIGN
MAIN --> TTS
MAIN --> EXCHANGE
MAIN --> FEEDBACK
SIGN --> SIGN_SVC
EXCHANGE --> EXCHANGE_SVC
EXCHANGE --> QUOTA_SVC
TTS --> AUTH
FEEDBACK --> AUTH
SIGN_SVC --> DB
EXCHANGE_SVC --> DB
USER_SVC --> DB
DB --> DBOPS
DBOPS --> SCHEMA
```

**图表来源**
- [backend/main.py:34-47](file://backend/main.py#L34-L47)
- [backend/routers/sign.py:1-21](file://backend/routers/sign.py#L1-L21)
- [backend/routers/tts.py:1-178](file://backend/routers/tts.py#L1-L178)
- [backend/routers/exchange.py:1-19](file://backend/routers/exchange.py#L1-L19)
- [backend/routers/feedback.py:1-172](file://backend/routers/feedback.py#L1-L172)
- [backend/auth.py:40-54](file://backend/auth.py#L40-L54)
- [backend/services/sign_service.py:1-81](file://backend/services/sign_service.py#L1-L81)
- [backend/services/exchange_service.py:1-52](file://backend/services/exchange_service.py#L1-L52)
- [backend/services/quota_service.py:1-701](file://backend/services/quota_service.py#L1-L701)
- [backend/database.py:17-27](file://backend/database.py#L17-L27)
- [backend/db_operations.py:1-159](file://backend/db_operations.py#L1-L159)
- [backend/migrations/schema.sql:6-378](file://backend/migrations/schema.sql#L6-L378)

**章节来源**
- [backend/main.py:34-47](file://backend/main.py#L34-L47)
- [backend/migrations/schema.sql:6-378](file://backend/migrations/schema.sql#L6-L378)

## 核心组件
- 应用入口与路由注册：在主程序中注册所有业务路由，并提供健康检查接口。
- 认证中间件：通过JWT令牌解析与用户校验，确保接口调用的安全性。
- 服务层：封装具体的业务逻辑，如签到、兑换、配额管理、用户信息等。
- 数据访问层：统一的数据库连接与操作封装，支持事务与查询构建。

**章节来源**
- [backend/main.py:10-18](file://backend/main.py#L10-L18)
- [backend/auth.py:40-54](file://backend/auth.py#L40-L54)
- [backend/database.py:17-27](file://backend/database.py#L17-L27)
- [backend/db_operations.py:12-43](file://backend/db_operations.py#L12-L43)

## 架构概览
系统采用分层架构，路由层负责HTTP请求处理与参数校验，服务层封装业务规则，数据访问层提供统一的数据操作能力。认证中间件贯穿整个请求链路，确保接口安全。

```mermaid
graph TB
CLIENT["客户端"]
ROUTER["路由层<br/>routers/*"]
SERVICE["服务层<br/>services/*"]
DAO["数据访问层<br/>database.py / db_operations.py"]
DBMS["数据库<br/>MySQL"]
CLIENT --> ROUTER
ROUTER --> SERVICE
SERVICE --> DAO
DAO --> DBMS
```

**图表来源**
- [backend/main.py:34-47](file://backend/main.py#L34-L47)
- [backend/routers/sign.py:1-21](file://backend/routers/sign.py#L1-L21)
- [backend/services/sign_service.py:1-81](file://backend/services/sign_service.py#L1-L81)
- [backend/database.py:17-27](file://backend/database.py#L17-L27)
- [backend/db_operations.py:65-109](file://backend/db_operations.py#L65-L109)

## 详细组件分析

### 签到功能
- 接口列表
  - GET /api/sign/status：查询当前用户的签到状态
  - POST /api/sign/in：执行签到操作
- 权限要求
  - 需要有效的JWT访问令牌（Authorization头）
- 参数与响应
  - 请求头：Authorization: Bearer <token>
  - 响应字段：success、signed_days、last_sign_date、consecutive_days、cocoa_beans
- 业务逻辑
  - 根据用户ID查询签到记录与用户信息，计算连续签到天数与奖励面豆数量
  - 支持7天与14天额外奖励叠加
- 错误处理
  - 未登录：401
  - 用户不存在：404
  - 今日已签到：400
  - 数据库异常：500

```mermaid
sequenceDiagram
participant C as "客户端"
participant R as "签到路由"
participant S as "签到服务"
participant D as "数据库"
C->>R : POST /api/sign/in
R->>R : 解析JWT令牌
R->>S : do_sign(user_id)
S->>D : 查询用户信息
S->>D : 检查今日签到记录
alt 已签到
S-->>R : 返回失败消息
R-->>C : 400 错误
else 未签到
S->>D : 插入签到记录
S->>D : 更新用户面豆与连续天数
S-->>R : 返回成功结果
R-->>C : 200 成功
end
```

**图表来源**
- [backend/routers/sign.py:14-21](file://backend/routers/sign.py#L14-L21)
- [backend/services/sign_service.py:22-81](file://backend/services/sign_service.py#L22-L81)
- [backend/auth.py:40-54](file://backend/auth.py#L40-L54)

**章节来源**
- [backend/routers/sign.py:7-21](file://backend/routers/sign.py#L7-L21)
- [backend/services/sign_service.py:5-81](file://backend/services/sign_service.py#L5-L81)
- [backend/auth.py:40-54](file://backend/auth.py#L40-L54)

### TTS语音合成
- 接口列表
  - POST /api/tts：一次性返回完整音频（base64）
  - POST /api/tts/stream：流式返回音频片段（NDJSON）
- 权限要求
  - 需要有效的JWT访问令牌（Authorization头）
- 配置要求
  - 环境变量：VOLCENGINE_APP_ID、VOLCENGINE_ACCESS_KEY、VOLCENGINE_TTS_RESOURCE_ID、VOLCENGINE_TTS_SPEAKER
- 参数与响应
  - 请求体：text（待合成文本）
  - 响应：success、audio（base64）、format（mp3）
- 业务逻辑
  - 调用火山引擎TTS服务，支持完整音频与流式音频两种模式
  - 流式模式返回NDJSON格式，每行一个JSON对象
- 错误处理
  - 配置缺失：500
  - 上游服务错误：502
  - 连接失败：502
  - 无音频数据：500

```mermaid
sequenceDiagram
participant C as "客户端"
participant R as "TTS路由"
participant E as "火山引擎TTS"
participant L as "日志"
C->>R : POST /api/tts
R->>R : 校验环境变量
R->>E : 发送POST请求
E-->>R : 返回音频数据流
R->>R : 拼接base64片段
alt 正常
R-->>C : 200 {success, audio, format}
else 异常
R->>L : 记录错误
R-->>C : 502 或 500
end
```

**图表来源**
- [backend/routers/tts.py:25-97](file://backend/routers/tts.py#L25-L97)
- [backend/routers/tts.py:100-178](file://backend/routers/tts.py#L100-L178)
- [backend/config.py:12-17](file://backend/config.py#L12-L17)

**章节来源**
- [backend/routers/tts.py:13-97](file://backend/routers/tts.py#L13-L97)
- [backend/routers/tts.py:100-178](file://backend/routers/tts.py#L100-L178)
- [backend/config.py:12-17](file://backend/config.py#L12-L17)

### 积分兑换
- 接口列表
  - POST /api/exchange/analysis：用50面豆兑换1次免费高级复盘
  - POST /api/exchange/mock：用5面豆兑换1次AI模拟面试
- 权限要求
  - 需要有效的JWT访问令牌（Authorization头）
- 参数与响应
  - 请求头：Authorization: Bearer <token>
  - 响应：success、message、review_quota或mock_quota、cocoa_beans
- 业务逻辑
  - 扣除相应面豆，授予对应配额，返回新的配额与余额
- 错误处理
  - 用户不存在：404
  - 面豆不足：400

```mermaid
flowchart TD
Start(["开始"]) --> CheckBeans["检查面豆余额"]
CheckBeans --> Enough{"余额充足？"}
Enough --> |否| ReturnError["返回错误：面豆不足"]
Enough --> |是| Deduct["扣除相应面豆"]
Deduct --> GrantQuota["授予对应配额"]
GrantQuota --> UpdateUser["更新用户信息"]
UpdateUser --> ReturnSuccess["返回成功结果"]
ReturnError --> End(["结束"])
ReturnSuccess --> End
```

**图表来源**
- [backend/routers/exchange.py:7-19](file://backend/routers/exchange.py#L7-L19)
- [backend/services/exchange_service.py:7-52](file://backend/services/exchange_service.py#L7-L52)
- [backend/services/quota_service.py:510-520](file://backend/services/quota_service.py#L510-L520)

**章节来源**
- [backend/routers/exchange.py:7-19](file://backend/routers/exchange.py#L7-L19)
- [backend/services/exchange_service.py:7-52](file://backend/services/exchange_service.py#L7-L52)
- [backend/services/quota_service.py:510-520](file://backend/services/quota_service.py#L510-L520)

### 意见反馈
- 接口列表
  - POST /api/feedback/submit：提交反馈
  - GET /api/feedback/list：分页获取反馈列表
  - POST /api/feedback/reply：管理员回复反馈（仅作者）
  - POST /api/feedback/quiz_submit：提交问卷并发放面豆
  - GET /api/feedback/quiz_status：查询问卷提交状态
- 权限要求
  - 多数接口需要JWT令牌
  - 回复接口仅允许特定手机号作者
- 参数与响应
  - 提交反馈：content必填，field可选，返回id
  - 列表接口：分页参数page、limit，返回总数与列表
  - 回复接口：feedback_id与reply，仅作者可调用
  - 问卷接口：提交表单并发放10面豆
  - 状态接口：返回submitted布尔值
- 错误处理
  - 内容长度不足：400
  - 未授权：401
  - 无权限：403
  - 不存在：404

**章节来源**
- [backend/routers/feedback.py:41-172](file://backend/routers/feedback.py#L41-L172)
- [backend/auth.py:40-54](file://backend/auth.py#L40-L54)

### 系统状态与健康监控
- 健康检查
  - GET /health：返回服务健康状态
- 页面路由
  - GET /：返回首页
  - GET /profile.html、/login.html等：返回静态页面
- 静态资源
  - GET /{page}.html：返回对应HTML页面，不存在则404

**章节来源**
- [backend/main.py:64-74](file://backend/main.py#L64-L74)
- [backend/main.py:52-58](file://backend/main.py#L52-L58)

## 依赖分析
- 路由依赖
  - 主程序注册所有业务路由，包括签到、TTS、兑换、反馈等
- 认证依赖
  - 所有受保护接口均依赖JWT令牌解析
- 数据库依赖
  - 服务层通过统一的数据库上下文与操作封装进行数据访问
- 外部服务依赖
  - TTS接口依赖火山引擎外部服务

```mermaid
graph LR
MAIN["main.py"] --> SIGN_R["routers/sign.py"]
MAIN --> TTS_R["routers/tts.py"]
MAIN --> EXCHANGE_R["routers/exchange.py"]
MAIN --> FEEDBACK_R["routers/feedback.py"]
SIGN_R --> SIGN_SVC["services/sign_service.py"]
EXCHANGE_R --> EXCHANGE_SVC["services/exchange_service.py"]
EXCHANGE_SVC --> QUOTA_SVC["services/quota_service.py"]
TTS_R --> AUTH["auth.py"]
FEEDBACK_R --> AUTH
SIGN_SVC --> DB["database.py"]
EXCHANGE_SVC --> DB
QUOTA_SVC --> DB
DB --> DBOPS["db_operations.py"]
DBOPS --> SCHEMA["migrations/schema.sql"]
```

**图表来源**
- [backend/main.py:34-47](file://backend/main.py#L34-L47)
- [backend/routers/sign.py:1-21](file://backend/routers/sign.py#L1-L21)
- [backend/routers/tts.py:1-178](file://backend/routers/tts.py#L1-L178)
- [backend/routers/exchange.py:1-19](file://backend/routers/exchange.py#L1-L19)
- [backend/routers/feedback.py:1-172](file://backend/routers/feedback.py#L1-L172)
- [backend/services/sign_service.py:1-81](file://backend/services/sign_service.py#L1-L81)
- [backend/services/exchange_service.py:1-52](file://backend/services/exchange_service.py#L1-L52)
- [backend/services/quota_service.py:1-701](file://backend/services/quota_service.py#L1-L701)
- [backend/database.py:17-27](file://backend/database.py#L17-L27)
- [backend/db_operations.py:1-159](file://backend/db_operations.py#L1-L159)
- [backend/migrations/schema.sql:6-378](file://backend/migrations/schema.sql#L6-L378)

**章节来源**
- [backend/main.py:34-47](file://backend/main.py#L34-L47)
- [backend/auth.py:40-54](file://backend/auth.py#L40-L54)
- [backend/database.py:17-27](file://backend/database.py#L17-L27)
- [backend/db_operations.py:65-109](file://backend/db_operations.py#L65-L109)

## 性能考虑
- 缓存策略
  - TTL缓存装饰器：30秒过期，减少重复查询
  - 用户信息与统计数据使用缓存，降低数据库压力
- 数据库优化
  - 统一的数据库上下文管理，避免连接泄漏
  - 查询条件构造器支持多种比较操作符
- 接口性能
  - TTS流式接口支持实时音频传输，提升用户体验
  - 分页接口支持大数据量场景下的高效查询

**章节来源**
- [backend/services/user_service.py:15-42](file://backend/services/user_service.py#L15-L42)
- [backend/database.py:17-27](file://backend/database.py#L17-L27)
- [backend/db_operations.py:45-109](file://backend/db_operations.py#L45-L109)
- [backend/routers/tts.py:100-178](file://backend/routers/tts.py#L100-L178)

## 故障排除指南
- 认证失败
  - 检查Authorization头格式是否为Bearer <token>
  - 确认JWT密钥与算法配置正确
- 数据库连接问题
  - 检查MySQL配置与连接参数
  - 确认数据库表结构与迁移脚本一致
- TTS服务异常
  - 确认火山引擎配置环境变量
  - 检查网络连通性与超时设置
- 权限与配额问题
  - 核面对豆余额与兑换规则
  - 检查用户配额明细与有效期

**章节来源**
- [backend/auth.py:40-54](file://backend/auth.py#L40-L54)
- [backend/database.py:5-14](file://backend/database.py#L5-L14)
- [backend/config.py:12-17](file://backend/config.py#L12-L17)
- [backend/services/exchange_service.py:13-15](file://backend/services/exchange_service.py#L13-L15)

## 结论
本文档全面覆盖了面霸平台的系统状态API，包括签到、TTS语音合成、积分兑换与意见反馈等核心功能。通过清晰的接口定义、权限控制、错误处理与性能优化建议，帮助开发者快速集成与维护系统。在系统维护期间，建议启用降级策略（如TTS降级为本地音频或提示），并提供故障转移方案以保障用户体验。

## 附录

### 数据模型图
```mermaid
erDiagram
USERS {
int id PK
varchar user_id UK
varchar username
varchar password_hash
varchar nickname
text avatar
varchar phone
varchar email
varchar membership_type
datetime membership_expire_at
int usage_audio_seconds
int usage_count
varchar invite_code
varchar invited_by
int invite_count
int invite_bonus
int cocoa_beans
int mianbeans
date last_sign_date
int consecutive_days
int pdf_quota
int copy_quota
int mock_quota
datetime last_login_at
int login_count
datetime created_at
datetime updated_at
}
USER_SIGNED_DAYS {
int id PK
varchar user_id FK
date sign_date
datetime created_at
}
PRODUCTS {
int id PK
varchar product_id UK
varchar name
varchar type
decimal price
int times
int max_duration
int expire_days
int review_times
int mock_times
varchar plan_id
datetime created_at
datetime updated_at
}
USER_QUOTAS {
int id PK
varchar user_id UK
int review_quota
int mock_quota
int review_premium
int review_basic
int mock_premium
int mock_basic
datetime created_at
datetime updated_at
}
USER_MEMBERSHIP {
int id PK
varchar user_id UK
varchar plan_id
datetime expire_at
datetime week_start
int review_used_week
int mock_used_week
datetime created_at
datetime updated_at
}
USER_QUOTA_ITEMS {
int id PK
varchar uuid UK
varchar user_id FK
varchar quota_type
varchar source
int remaining
datetime expires_at
datetime created_at
varchar order_id
int max_duration
varchar level
boolean can_export
boolean no_watermark
boolean copy_allowed
boolean priority
int history_keep_months
varchar product_id
}
ORDERS {
int id PK
varchar order_id UK
varchar user_id FK
varchar product_id
varchar product_type
varchar product_name
int quantity
decimal amount
varchar status
varchar payment_type
varchar payment_method
varchar transaction_id
varchar client_ip
datetime created_at
datetime updated_at
datetime paid_at
}
INTERVIEW_RECORDS {
int id PK
varchar record_id UK
varchar user_id FK
varchar audio_filename
int audio_duration
text tos_url
varchar asr_task_id
text raw_text
text full_text
json speaker_roles
json qa_pairs
json analysis_result
json summary
boolean can_export
boolean can_copy
varchar status
datetime created_at
datetime updated_at
}
MOCK_SESSIONS {
int id PK
varchar session_id UK
varchar user_id FK
varchar record_id
varchar title
json questions
json optimized_answers
varchar status
int current_index
int total_score
varchar position
varchar level
json config
datetime created_at
datetime updated_at
datetime ended_at
datetime completed_at
}
MOCK_INTERVIEW_REPORTS {
int id PK
varchar report_id UK
varchar user_id FK
varchar record_id
varchar title
varchar audio_filename
json qa_pairs
int total_score
int max_score
varchar status
json audio_urls
datetime created_at
datetime updated_at
}
FEEDBACKS {
int id PK
varchar user_id FK
varchar avatar
varchar field
text content
datetime created_at
text admin_reply
datetime admin_reply_at
int likes
}
QUIZ_SUBMISSIONS {
int id PK
varchar user_id UK
varchar q1
varchar q2
varchar q3
int q4_review
int q4_mock
text q5
text q6
text q7
text q8
int q9
datetime submitted_at
}
USERS ||--o{ USER_SIGNED_DAYS : "has"
USERS ||--o{ USER_QUOTA_ITEMS : "owns"
USERS ||--o{ ORDERS : "places"
USERS ||--o{ INTERVIEW_RECORDS : "creates"
USERS ||--o{ MOCK_SESSIONS : "participates"
USERS ||--o{ FEEDBACKS : "submits"
USERS ||--o{ QUIZ_SUBMISSIONS : "completes"
PRODUCTS ||--o{ ORDERS : "included_in"
USER_QUOTA_ITEMS ||--o{ ORDERS : "granted_by"
MOCK_SESSIONS ||--o{ MOCK_INTERVIEW_REPORTS : "generates"
```

**图表来源**
- [backend/migrations/schema.sql:6-378](file://backend/migrations/schema.sql#L6-L378)