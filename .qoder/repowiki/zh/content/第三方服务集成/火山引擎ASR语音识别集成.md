# 火山引擎ASR语音识别集成

<cite>
**本文档引用的文件**
- [main.py](file://backend/main.py)
- [config.py](file://backend/config.py)
- [websocket_asr.py](file://backend/routers/websocket_asr.py)
- [recognize.py](file://backend/src/routes/recognize.py)
- [upload.py](file://backend/src/routes/upload.py)
- [volc_token.py](file://backend/services/volc_token.py)
- [quota_service.py](file://backend/services/quota_service.py)
- [auth.py](file://backend/auth.py)
- [database.py](file://backend/database.py)
- [models.py](file://backend/models.py)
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
10. [附录](#附录)

## 简介
本文件为火山引擎ASR语音识别服务的详细集成文档，覆盖标准版与大模型极速版两种模式的配置与使用方法。文档重点包括：
- API密钥配置与端点设置
- 资源ID管理
- 音频文件上传、语音识别提交、状态查询与结果获取的完整流程
- 错误处理、重试机制与超时配置
- 性能优化建议、成本控制策略与监控指标
- 服务认证、Token管理与配额控制

## 项目结构
后端采用FastAPI框架，ASR相关能力分布在以下模块：
- 配置层：集中管理火山引擎ASR与TOS配置
- 路由层：提供WebSocket代理与HTTP识别接口
- 服务层：封装Token生成、配额控制与业务逻辑
- 数据层：数据库连接与表结构定义

```mermaid
graph TB
subgraph "应用入口"
MAIN["main.py<br/>FastAPI应用启动"]
end
subgraph "配置层"
CONFIG["config.py<br/>ASR/TOS/LLM配置"]
end
subgraph "路由层"
WS["websocket_asr.py<br/>WebSocket ASR代理"]
UPLOAD["upload.py<br/>音频文件上传"]
RECOG["recognize.py<br/>HTTP识别接口"]
end
subgraph "服务层"
TOKEN["volc_token.py<br/>火山引擎Token生成"]
QUOTA["quota_service.py<br/>配额与权限控制"]
AUTH["auth.py<br/>JWT认证"]
DB["database.py<br/>数据库连接"]
end
MAIN --> CONFIG
MAIN --> WS
MAIN --> UPLOAD
MAIN --> RECOG
WS --> AUTH
WS --> DB
RECOG --> CONFIG
UPLOAD --> CONFIG
TOKEN --> CONFIG
QUOTA --> DB
```

**图表来源**
- [main.py:1-102](file://backend/main.py#L1-L102)
- [config.py:1-71](file://backend/config.py#L1-L71)
- [websocket_asr.py:1-122](file://backend/routers/websocket_asr.py#L1-L122)
- [recognize.py:1-112](file://backend/src/routes/recognize.py#L1-L112)
- [upload.py:1-38](file://backend/src/routes/upload.py#L1-L38)
- [volc_token.py:1-56](file://backend/services/volc_token.py#L1-L56)
- [quota_service.py:1-701](file://backend/services/quota_service.py#L1-L701)
- [auth.py:1-69](file://backend/auth.py#L1-L69)
- [database.py:1-88](file://backend/database.py#L1-L88)

**章节来源**
- [main.py:1-102](file://backend/main.py#L1-L102)
- [config.py:1-71](file://backend/config.py#L1-L71)

## 核心组件
- 配置管理：集中定义火山引擎ASR标准版与大模型极速版的端点、资源ID及鉴权参数
- WebSocket代理：实时音频流转发与结果回传，支持超时与断开处理
- HTTP识别接口：基于签名的音频识别调用，支持文件上传与直接识别
- Token服务：生成火山引擎Bearer Token用于API访问
- 配额服务：用户配额与权限控制，支持优先级与过期时间策略
- 认证服务：JWT令牌解析与用户校验

**章节来源**
- [config.py:11-22](file://backend/config.py#L11-L22)
- [websocket_asr.py:36-122](file://backend/routers/websocket_asr.py#L36-L122)
- [recognize.py:15-112](file://backend/src/routes/recognize.py#L15-L112)
- [volc_token.py:8-56](file://backend/services/volc_token.py#L8-L56)
- [quota_service.py:161-203](file://backend/services/quota_service.py#L161-L203)
- [auth.py:40-69](file://backend/auth.py#L40-L69)

## 架构概览
下图展示ASR识别的端到端流程，包括标准版与大模型极速版两种模式：

```mermaid
sequenceDiagram
participant Client as "客户端"
participant API as "FastAPI路由"
participant ASR as "火山引擎ASR"
participant Token as "Token服务"
participant DB as "数据库"
Client->>API : "上传音频/发起识别请求"
API->>Token : "获取或验证Token"
Token-->>API : "返回Token"
API->>ASR : "提交识别任务/查询结果"
ASR-->>API : "返回识别结果"
API->>DB : "记录使用情况/更新配额"
DB-->>API : "确认更新"
API-->>Client : "返回识别文本"
```

**图表来源**
- [websocket_asr.py:36-122](file://backend/routers/websocket_asr.py#L36-L122)
- [recognize.py:39-112](file://backend/src/routes/recognize.py#L39-L112)
- [volc_token.py:8-56](file://backend/services/volc_token.py#L8-L56)
- [quota_service.py:161-203](file://backend/services/quota_service.py#L161-L203)

## 详细组件分析

### 配置管理（config.py）
- 标准版ASR配置
  - APP_ID、ACCESS_KEY、SECRET_KEY_VOLC：用于签名与鉴权
  - SUBMIT_ENDPOINT、QUERY_ENDPOINT：提交与查询端点
  - RESOURCE_ID：标准版资源ID
- 大模型极速版配置
  - FAST_ASR_ENDPOINT：极速版识别端点
  - FAST_ASR_RESOURCE_ID：极速版资源ID
- TOS对象存储配置
  - AK、SK、BUCKET、ENDPOINT、REGION：用于音频文件存储
- 其他服务配置
  - JWT密钥、Ark/通义千问API配置、ZPay支付配置等

**章节来源**
- [config.py:11-28](file://backend/config.py#L11-L28)

### WebSocket ASR代理（websocket_asr.py）
- 功能概述
  - 建立与火山引擎ASR的WebSocket连接
  - 接收前端PCM音频数据并转发至ASR
  - 实时接收识别结果并回传给前端
  - 支持超时检测与异常处理
- 关键流程
  - 用户认证：从查询参数提取token并解析用户信息
  - 连接建立：拼接签名参数并连接wss://openspeech.bytedance.com/api/v2/asr
  - 配置发送：发送start事件与识别配置
  - 音频转发：持续转发PCM音频数据
  - 结果回传：解析ASR结果并发送给前端
  - 超时处理：等待ack超时则返回错误
- 错误处理
  - 缺少token、无效token、用户不存在等情况直接关闭连接
  - 异常捕获并尝试向前端发送错误信息

```mermaid
sequenceDiagram
participant Client as "前端客户端"
participant WS as "WebSocket代理"
participant Volcano as "火山引擎ASR"
Client->>WS : "连接请求(携带token)"
WS->>WS : "解析token并校验用户"
WS->>Volcano : "建立wss连接(含签名)"
Volcano-->>WS : "返回ack"
WS->>Volcano : "发送start配置"
loop "音频流"
Client->>WS : "PCM音频片段"
WS->>Volcano : "转发音频"
Volcano-->>WS : "识别中间结果/最终结果"
WS-->>Client : "回传识别文本"
end
Client->>WS : "断开连接"
WS->>Volcano : "发送end事件"
```

**图表来源**
- [websocket_asr.py:36-122](file://backend/routers/websocket_asr.py#L36-L122)

**章节来源**
- [websocket_asr.py:13-34](file://backend/routers/websocket_asr.py#L13-L34)
- [websocket_asr.py:47-78](file://backend/routers/websocket_asr.py#L47-L78)
- [websocket_asr.py:79-110](file://backend/routers/websocket_asr.py#L79-L110)

### HTTP识别接口（recognize.py）
- 功能概述
  - 基于签名的音频识别调用
  - 支持MP3/WAV等音频格式
  - 返回识别文本结果
- 关键流程
  - 文件读取：打开本地音频文件
  - 参数构建：设置Content-Type、X-Top-请求头
  - 签名生成：HMAC-SHA256算法生成Authorization
  - 请求发送：POST到speech.{REGION}.volces.com/api/v2/asr/transcribe
  - 结果解析：提取result.text
- 超时与错误处理
  - 设置请求超时为60秒
  - 对HTTP状态码非200与异常进行统一错误处理

```mermaid
flowchart TD
Start(["开始"]) --> CheckKey["检查API密钥配置"]
CheckKey --> ReadFile["读取音频文件"]
ReadFile --> BuildParams["构建请求参数与头部"]
BuildParams --> GenSignature["生成HMAC-SHA256签名"]
GenSignature --> SendReq["发送POST请求"]
SendReq --> RespCode{"响应状态码==200?"}
RespCode --> |否| HandleError["抛出HTTP异常"]
RespCode --> |是| ParseResult["解析JSON并提取文本"]
ParseResult --> ReturnText["返回识别文本"]
HandleError --> End(["结束"])
ReturnText --> End
```

**图表来源**
- [recognize.py:24-83](file://backend/src/routes/recognize.py#L24-L83)
- [recognize.py:85-100](file://backend/src/routes/recognize.py#L85-L100)

**章节来源**
- [recognize.py:39-112](file://backend/src/routes/recognize.py#L39-L112)

### 文件上传（upload.py）
- 功能概述
  - 接收音频文件上传，限制扩展名为.mp3、.mp4、.m4a、.wav
  - 生成唯一文件名并保存到临时目录
- 安全与健壮性
  - 扩展名白名单校验
  - 临时目录自动创建
  - 异常捕获并返回友好错误信息

**章节来源**
- [upload.py:18-38](file://backend/src/routes/upload.py#L18-L38)

### Token管理（volc_token.py）
- 功能概述
  - 生成火山引擎Bearer Token，支持子账号
  - 实现标准化的签名流程（HMAC-SHA256）
- 关键步骤
  - 组装Canonical Request与StringToSign
  - 计算SigningKey并生成Signature
  - 发送POST请求获取Token
- 错误处理
  - 非200状态码抛出异常并包含原始响应内容

**章节来源**
- [volc_token.py:8-56](file://backend/services/volc_token.py#L8-L56)

### 配额与权限控制（quota_service.py）
- 功能概述
  - 用户配额与会员计划的综合管理
  - 支持premium与basic级别优先级
  - TTL缓存优化查询性能
- 核心能力
  - 配额扣减：按优先级与过期时间顺序扣减
  - 会员配额：按周使用量与有效期控制
  - 最大录音时长：根据配额级别返回不同上限
  - 权限判定：导出、复制、无水印等特性判断
- 事务与一致性
  - 使用数据库事务保证扣减一致性
  - 自动清理过期配额批次

```mermaid
flowchart TD
Start(["开始扣减"]) --> CleanExpired["清理过期配额"]
CleanExpired --> Premium["优先扣减premium配额"]
Premium --> Basic{"是否仍有缺口?"}
Basic --> |是| BasicDeduct["扣减basic配额"]
Basic --> |否| Update["更新总配额并清理缓存"]
BasicDeduct --> Update
Update --> End(["结束"])
```

**图表来源**
- [quota_service.py:161-203](file://backend/services/quota_service.py#L161-L203)
- [quota_service.py:354-401](file://backend/services/quota_service.py#L354-L401)

**章节来源**
- [quota_service.py:161-203](file://backend/services/quota_service.py#L161-L203)
- [quota_service.py:354-401](file://backend/services/quota_service.py#L354-L401)
- [quota_service.py:426-471](file://backend/services/quota_service.py#L426-L471)

### 认证与授权（auth.py）
- 功能概述
  - JWT令牌编码与解码
  - 用户身份解析与校验
  - 可选认证头支持
- 关键流程
  - 从Header解析token
  - 解码并获取用户ID
  - 查询数据库确认用户存在

**章节来源**
- [auth.py:40-69](file://backend/auth.py#L40-L69)

### 数据库连接（database.py）
- 功能概述
  - 提供MySQL连接上下文管理器
  - 定义基础查询构造器（兼容TinyDB风格）
- 应用场景
  - 配额服务与用户信息查询
  - 订单与分析任务记录

**章节来源**
- [database.py:17-88](file://backend/database.py#L17-L88)

## 依赖关系分析

```mermaid
graph TB
MAIN["main.py"] --> ROUTERS["路由模块"]
ROUTERS --> WS["websocket_asr.py"]
ROUTERS --> UPLOAD["upload.py"]
ROUTERS --> RECOG["recognize.py"]
WS --> AUTH["auth.py"]
WS --> DB["database.py"]
RECOG --> CONFIG["config.py"]
TOKEN["volc_token.py"] --> CONFIG
QUOTA["quota_service.py"] --> DB
AUTH --> DB
```

**图表来源**
- [main.py:34-47](file://backend/main.py#L34-L47)
- [websocket_asr.py:1-122](file://backend/routers/websocket_asr.py#L1-L122)
- [upload.py:1-38](file://backend/src/routes/upload.py#L1-L38)
- [recognize.py:1-112](file://backend/src/routes/recognize.py#L1-L112)
- [auth.py:1-69](file://backend/auth.py#L1-L69)
- [database.py:1-88](file://backend/database.py#L1-L88)
- [volc_token.py:1-56](file://backend/services/volc_token.py#L1-L56)
- [quota_service.py:1-701](file://backend/services/quota_service.py#L1-L701)

**章节来源**
- [main.py:34-47](file://backend/main.py#L34-L47)

## 性能考虑
- WebSocket模式
  - 低延迟实时识别，适合交互式场景
  - 建议前端以固定帧大小发送音频，避免过大导致延迟
  - 后端对ack等待设置合理超时，防止长时间阻塞
- HTTP模式
  - 单次请求完成识别，适合批量处理
  - 建议在客户端压缩音频或降低采样率以减少传输时间
- Token与签名
  - Token生成遵循标准签名流程，建议缓存短期有效Token
  - 签名计算复杂度较低，但应避免频繁重复计算
- 配额与并发
  - premium配额优先使用，减少排队等待
  - 合理设置最大录音时长，避免超时或资源浪费

## 故障排除指南
- WebSocket连接问题
  - 缺少token或token无效：检查前端是否正确传递token
  - ack超时：检查网络连通性与签名参数
  - 断开连接：确认前端主动断开或异常中断
- HTTP识别失败
  - API密钥未配置：检查环境变量是否正确加载
  - 文件读取失败：确认文件路径与权限
  - 响应非200：查看服务端返回的具体错误信息
- 配额不足
  - premium配额优先扣减，不足时再扣basic
  - 检查会员计划的有效期与周使用量
- 认证失败
  - JWT解码失败：检查密钥与算法配置
  - 用户不存在：确认用户ID与数据库一致

**章节来源**
- [websocket_asr.py:13-34](file://backend/routers/websocket_asr.py#L13-L34)
- [websocket_asr.py:72-78](file://backend/routers/websocket_asr.py#L72-L78)
- [recognize.py:40-49](file://backend/src/routes/recognize.py#L40-L49)
- [recognize.py:85-99](file://backend/src/routes/recognize.py#L85-L99)
- [quota_service.py:161-203](file://backend/services/quota_service.py#L161-L203)
- [auth.py:40-69](file://backend/auth.py#L40-L69)

## 结论
本集成文档提供了火山引擎ASR服务的标准版与大模型极速版的完整配置与使用指南。通过WebSocket与HTTP两种模式，结合Token管理与配额控制，能够满足从实时交互到批量处理的不同场景需求。建议在生产环境中关注超时配置、错误处理与性能优化，并配合监控指标持续改进。

## 附录

### API端点与资源ID对照
- 标准版ASR
  - 提交端点：SUBMIT_ENDPOINT
  - 查询端点：QUERY_ENDPOINT
  - 资源ID：RESOURCE_ID
- 大模型极速版ASR
  - 识别端点：FAST_ASR_ENDPOINT
  - 资源ID：FAST_ASR_RESOURCE_ID

**章节来源**
- [config.py:11-22](file://backend/config.py#L11-L22)

### 配置项清单
- 火山引擎ASR（标准版）
  - VOLCENGINE_APP_ID
  - VOLCENGINE_ACCESS_KEY
  - VOLCENGINE_SECRET_KEY
- 火山引擎ASR（大模型极速版）
  - VOLCENGINE_REGION
- TOS对象存储
  - VOLCENGINE_TOS_AK
  - VOLCENGINE_TOS_SK
  - VOLCENGINE_TOS_BUCKET
  - VOLCENGINE_TOS_ENDPOINT
  - VOLCENGINE_TOS_REGION

**章节来源**
- [config.py:12-28](file://backend/config.py#L12-L28)