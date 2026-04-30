# API接口文档

<cite>
**本文档引用的文件**
- [backend/main.py](file://backend/main.py)
- [backend/auth.py](file://backend/auth.py)
- [backend/models.py](file://backend/models.py)
- [backend/config.py](file://backend/config.py)
- [backend/routers/auth.py](file://backend/routers/auth.py)
- [backend/routers/user.py](file://backend/routers/user.py)
- [backend/routers/interview.py](file://backend/routers/interview.py)
- [backend/routers/mock.py](file://backend/routers/mock.py)
- [backend/routers/payment.py](file://backend/routers/payment.py)
- [backend/routers/favorite.py](file://backend/routers/favorite.py)
- [backend/routers/history.py](file://backend/routers/history.py)
- [backend/routers/exchange.py](file://backend/routers/exchange.py)
- [backend/routers/sign.py](file://backend/routers/sign.py)
- [backend/routers/feedback.py](file://backend/routers/feedback.py)
</cite>

## 目录
1. [简介](#简介)
2. [项目结构](#项目结构)
3. [核心组件](#核心组件)
4. [架构总览](#架构总览)
5. [详细组件分析](#详细组件分析)
6. [依赖分析](#依赖分析)
7. [性能考虑](#性能考虑)
8. [故障排除指南](#故障排除指南)
9. [结论](#结论)
10. [附录](#附录)

## 简介
本文件为“面霸平台”的完整API接口文档，覆盖所有RESTful端点的HTTP方法、URL模式、请求参数、响应格式与错误处理策略。文档同时涵盖认证机制、权限控制、速率限制与安全考虑，并提供JSON Schema定义、使用示例与客户端集成最佳实践，帮助前后端开发者快速、准确地对接系统。

## 项目结构
后端采用FastAPI框架，路由按功能模块拆分，统一在主应用中注册。静态资源托管于/static目录，根路径返回首页，健康检查端点用于服务监控。

```mermaid
graph TB
A["应用入口<br/>backend/main.py"] --> B["认证路由<br/>routers/auth.py"]
A --> C["用户路由<br/>routers/user.py"]
A --> D["面试路由<br/>routers/interview.py"]
A --> E["模拟面试路由<br/>routers/mock.py"]
A --> F["支付路由<br/>routers/payment.py"]
A --> G["收藏路由<br/>routers/favorite.py"]
A --> H["历史路由<br/>routers/history.py"]
A --> I["兑换路由<br/>routers/exchange.py"]
A --> J["签到路由<br/>routers/sign.py"]
A --> K["反馈路由<br/>routers/feedback.py"]
A --> L["静态资源<br/>/static/*"]
A --> M["健康检查<br/>/health"]
```

图表来源
- [backend/main.py:34-47](file://backend/main.py#L34-L47)
- [backend/main.py:49-74](file://backend/main.py#L49-L74)

章节来源
- [backend/main.py:10-102](file://backend/main.py#L10-L102)

## 核心组件
- 认证与授权
  - 基于JWT的Bearer Token认证，支持可选用户上下文。
  - 通过Header传递Authorization: Bearer <token>。
  - 未登录或Token无效/过期/用户不存在时返回401。
- 权限控制
  - 多数端点依赖当前用户上下文，内部通过服务层校验资源归属。
  - 部分高级能力（导出/复制）受会员状态与配额影响。
- 错误处理
  - 统一以HTTP状态码与结构化响应体返回错误信息。
  - 常见错误：400（参数/业务错误）、401（未认证/Token无效）、402（余额/配额不足）、403（越权）、404（资源不存在）、500（服务异常）。
- 数据模型
  - 使用Pydantic模型定义请求参数的Schema与默认值，确保前后端契约一致。

章节来源
- [backend/auth.py:40-69](file://backend/auth.py#L40-L69)
- [backend/models.py:4-50](file://backend/models.py#L4-L50)

## 架构总览
系统采用“路由层-服务层-外部服务/存储”分层架构。路由层负责HTTP协议与参数校验；服务层封装业务逻辑与外部调用；外部服务包括火山ASR/TTS、TOS对象存储、ZPay支付等。

```mermaid
graph TB
subgraph "路由层"
R1["认证路由"]
R2["用户路由"]
R3["面试路由"]
R4["模拟面试路由"]
R5["支付路由"]
R6["收藏/历史/兑换/签到/反馈路由"]
end
subgraph "服务层"
S1["用户服务"]
S2["面试服务"]
S3["模拟面试服务"]
S4["支付服务"]
S5["配额/会员服务"]
S6["OCR/背景服务"]
S7["LLM服务"]
S8["TOS服务"]
S9["短信服务"]
end
subgraph "外部系统"
E1["火山ASR/TTS"]
E2["TOS对象存储"]
E3["ZPay支付"]
E4["短信服务"]
end
R1 --> S1
R2 --> S1
R2 --> S6
R2 --> S5
R3 --> S2
R3 --> S6
R3 --> S7
R4 --> S3
R4 --> S2
R4 --> S7
R5 --> S4
R6 --> S5
S1 --> E4
S2 --> E1
S3 --> E1
S7 --> E1
S6 --> E1
S8 --> E2
S4 --> E3
```

图表来源
- [backend/main.py:34-47](file://backend/main.py#L34-L47)
- [backend/routers/interview.py:1-25](file://backend/routers/interview.py#L1-L25)
- [backend/routers/mock.py:1-25](file://backend/routers/mock.py#L1-L25)
- [backend/routers/payment.py:1-12](file://backend/routers/payment.py#L1-L12)

## 详细组件分析

### 认证与用户管理
- 登录注册
  - POST /api/register：手机号+密码+验证码注册，验证码需经短信服务校验。
  - POST /api/login：手机号+密码登录。
  - POST /api/send_code：发送短信验证码（手机号格式校验）。
  - POST /api/login_by_phone：手机验证码登录。
  - POST /api/set_password：设置密码（需登录）。
  - PUT /api/user/nickname：修改昵称（需登录）。
  - POST /api/password/reset/send_code：重置密码-发送验证码（需登录）。
  - POST /api/password/reset/confirm：重置密码-确认（需登录，密码长度≥6）。
- 请求参数Schema
  - RegisterRequest：phone, password, code, invite_code(opt)
  - LoginRequest：phone, password
  - SendCodeRequest：phone
  - PhoneLoginRequest：phone, code, invite_code(opt)
  - SetPasswordRequest：password
  - ResetPasswordConfirmRequest：code, password
  - UpdateNicknameRequest：nickname
- 响应
  - 成功统一返回{"success": true, ...}，失败返回{"success": false, "message": "..."}或HTTP状态码。
- 安全与错误
  - 验证码错误/过期返回400。
  - 验证码发送失败返回500。
  - 密码重置时密码长度校验。
  - 未登录/Token无效/用户不存在返回401。

章节来源
- [backend/routers/auth.py:9-52](file://backend/routers/auth.py#L9-L52)
- [backend/models.py:4-31](file://backend/models.py#L4-L31)
- [backend/auth.py:40-69](file://backend/auth.py#L40-L69)

### 用户中心
- 个人信息
  - GET /api/user/info：获取用户信息（头像占位为空）。
  - PUT /api/user/profile：更新昵称/头像（可选）。
- 邀请与奖励
  - GET /api/user/invite_info：邀请人数、奖励、下一级目标进度与节省金额。
- 背景资料
  - POST /api/upload_background：上传简历/项目资料（PDF/JPG/PNG/MP4/TXT），提取文本并保存。
- 配额与权限
  - GET /api/user/quotas：剩余复盘/模拟次数与到期时间。
  - GET /api/user/quotas_detail：套餐内周使用情况与剩余量。
  - GET /api/user/permissions：导出/复制权限。
  - GET /api/user/quota_items：次数包明细。
  - GET /api/user/stats：用户统计。
- 错误与限制
  - 文件格式不支持返回400。
  - 文本提取/保存失败返回500。
  - 无权限/配额不足返回402。

章节来源
- [backend/routers/user.py:14-271](file://backend/routers/user.py#L14-L271)

### 面试复盘
- 录音上传与识别
  - POST /api/upload_and_recognize：上传音频（MP3/M4A/AAC/WAV），压缩至16kHz/单声道/64kbps MP3，上传TOS并极速ASR识别，返回record_id与识别结果。
- 文本分析
  - POST /api/analyze：基于对话文本与背景资料生成复盘分析。
  - POST /api/analyze_text：基于QA对生成对话文本并分析。
- 历史与反馈
  - GET /api/interview/list：获取最近复盘记录列表。
  - DELETE /api/interview/record/{record_id}：删除自己的记录。
  - POST /api/feedback：对某条记录的某个QA对提交有用性反馈。
  - POST /api/user/feedback：用户反馈（带类型/联系方式）。
  - GET /api/user/feedback：查询个人反馈列表。
  - POST /api/feedback/public：匿名公开反馈（登录可带用户信息）。
  - GET /api/feedback/public：获取公开反馈列表。
- 异步流程
  - POST /api/upload_and_analyze_async：异步上传+识别+分析，返回task_id并通过SSE推送进度。
  - POST /api/analyze_async：异步分析，返回task_id并通过SSE推送进度。
- 错误与限制
  - 不支持的音频格式/时长获取失败/配额不足/上传失败/识别失败/分析失败分别返回400/402/500。
  - 删除/查看记录需归属校验。

章节来源
- [backend/routers/interview.py:66-632](file://backend/routers/interview.py#L66-L632)

### 模拟面试
- 会话管理
  - POST /api/mock/create：基于面试记录或模拟报告创建会话，消耗模拟次数。
  - GET /api/mock/session/{session_id}：获取会话详情。
  - GET /api/mock/next_question/{session_id}：获取下一题。
  - POST /api/mock/answer：提交答案并评分，支持仅进度推进。
  - GET /api/mock/result/{session_id}：获取会话结果与历史对比。
- 报告与视频
  - POST /api/mock/finish_with_audios：批量上传音频并生成报告。
  - GET /api/mock/reports：获取用户所有模拟报告。
  - GET /api/mock/report/{report_id}：获取报告详情（根据会员状态开放导出/复制）。
  - POST /api/mock/upload_video：上传模拟面试视频并生成预签名URL。
  - GET /api/mock/session_video/{session_id}：获取会话视频URL。
- 错误与限制
  - 会话不存在/已完成/问题数不匹配返回400/404。
  - 次数不足返回402。

章节来源
- [backend/routers/mock.py:35-334](file://backend/routers/mock.py#L35-L334)

### 支付与订单
- 订单
  - POST /api/create_order：创建订单（含数量、支付方式）。
  - GET /api/order/{order_id}：查询订单（归属校验）。
  - GET /api/orders：查询当前用户所有订单。
  - POST /api/order/{order_id}/pay：对未支付订单发起支付，返回二维码URL。
- 回调
  - GET/POST /api/payment/callback：支付回调处理（兼容GET/POST与不同Content-Type）。
- 错误与限制
  - 商品不存在/订单状态不符/支付失败返回400/403/500。
  - 回调处理异常仍返回success以避免重复触发。

章节来源
- [backend/routers/payment.py:19-139](file://backend/routers/payment.py#L19-L139)

### 收藏、历史、签到、兑换、反馈
- 收藏
  - POST /api/favorite/add：添加收藏（record_id, qa_index）。
  - DELETE /api/favorite/remove：取消收藏。
  - GET /api/favorite/list：获取收藏列表。
  - GET /api/favorite/check：检查是否已收藏。
- 历史
  - POST /api/history/add：添加浏览历史。
  - GET /api/history/browse：获取浏览历史。
  - DELETE /api/history/clear：清空浏览历史。
  - GET /api/history/{record_id}：获取记录详情（根据会员状态开放导出/复制）。
- 签到
  - GET /api/sign/status：获取签到状态。
  - POST /api/sign/in：执行签到。
- 兑换
  - POST /api/exchange/analysis：兑换分析次数。
  - POST /api/exchange/mock：兑换模拟次数。
- 反馈
  - POST /api/feedback/submit：提交反馈。
  - GET /api/feedback/list：分页获取反馈列表。
  - POST /api/feedback/reply：作者回复（特定手机号）。
  - POST /api/feedback/quiz_submit：提交问卷并发放面豆。
  - GET /api/feedback/quiz_status：查询问卷提交状态。

章节来源
- [backend/routers/favorite.py:7-27](file://backend/routers/favorite.py#L7-L27)
- [backend/routers/history.py:25-73](file://backend/routers/history.py#L25-L73)
- [backend/routers/sign.py:7-21](file://backend/routers/sign.py#L7-L21)
- [backend/routers/exchange.py:7-19](file://backend/routers/exchange.py#L7-L19)
- [backend/routers/feedback.py:41-172](file://backend/routers/feedback.py#L41-L172)

## 依赖分析
- 认证依赖
  - JWT密钥、算法与过期时间由配置提供；数据库连接用于用户查询。
- 外部服务依赖
  - 火山引擎ASR/TTS、TOS对象存储、ZPay支付、短信服务等。
- 服务间耦合
  - 路由层依赖服务层；服务层依赖外部SDK与配置；部分服务共享数据库连接。

```mermaid
graph LR
Auth["认证模块<br/>auth.py"] --> Cfg["配置模块<br/>config.py"]
RAuth["认证路由<br/>routers/auth.py"] --> SUser["用户服务<br/>services.user_service"]
RUser["用户路由<br/>routers/user.py"] --> SQuota["配额服务<br/>services.quota_service"]
RUser --> SBack["背景服务<br/>services.background_service"]
RInt["面试路由<br/>routers/interview.py"] --> SInterview["面试服务<br/>services.interview_service"]
RInt --> SLLM["LLM服务<br/>services.llm_service"]
RMock["模拟面试路由<br/>routers/mock.py"] --> SMock["模拟面试服务<br/>services.mock_service"]
RPay["支付路由<br/>routers/payment.py"] --> SPay["支付服务<br/>services.payment_service"]
RPay --> SCfg["支付配置<br/>config.py"]
```

图表来源
- [backend/auth.py:1-69](file://backend/auth.py#L1-L69)
- [backend/config.py:6-71](file://backend/config.py#L6-L71)
- [backend/routers/interview.py:1-25](file://backend/routers/interview.py#L1-L25)
- [backend/routers/mock.py:1-25](file://backend/routers/mock.py#L1-L25)
- [backend/routers/payment.py:1-12](file://backend/routers/payment.py#L1-L12)

## 性能考虑
- 音频处理
  - 上传文件采用流式写入与分块读取，避免内存溢出。
  - 自动压缩音频至16kHz/单声道/64kbps MP3，降低传输与识别成本。
- 异步分析
  - 提供异步任务接口，通过SSE推送进度，提升用户体验。
- 时长与配额
  - 严格校验录音时长与用户配额，防止超限使用。
- 缓存与签名
  - 对象存储采用预签名URL，减少服务端转发压力。

## 故障排除指南
- 400 参数错误
  - 常见原因：手机号格式错误、验证码错误/过期、文件格式不支持、问题数量不匹配、密码长度不足。
- 401 未认证/Token无效
  - 检查Authorization头是否为Bearer <token>，确认Token未过期且用户存在。
- 402 余额/配额不足
  - 检查用户配额与会员状态，引导购买套餐或升级。
- 403 无权访问
  - 订单归属校验失败或越权操作。
- 404 资源不存在
  - 记录/会话/报告/订单等不存在。
- 500 服务异常
  - 外部服务调用失败（ASR/TOS/ZPay/短信）、OCR/文本提取异常。
- 建议排查步骤
  - 查看服务端日志与异常堆栈。
  - 确认网络连通性与外部服务凭证。
  - 校验请求参数与文件大小/格式限制。

章节来源
- [backend/routers/interview.py:66-219](file://backend/routers/interview.py#L66-L219)
- [backend/routers/mock.py:158-254](file://backend/routers/mock.py#L158-L254)
- [backend/routers/payment.py:36-82](file://backend/routers/payment.py#L36-L82)

## 结论
本API文档系统性梳理了面霸平台的认证、用户、面试复盘、模拟面试、支付、收藏/历史/签到/兑换/反馈等模块的端点与交互。通过明确的请求/响应Schema、错误处理策略与安全注意事项，可有效支撑前后端协作与生产环境稳定运行。建议在接入时优先完成认证与配额校验，合理使用异步接口与预签名URL，确保良好的用户体验与系统性能。

## 附录

### 认证与权限
- 认证方式：Bearer Token（JWT）
- Token位置：HTTP Header Authorization: Bearer <token>
- 未登录/Token无效/用户不存在：401
- 需要登录的端点：多数路由依赖当前用户上下文
- 会员与权限：导出/复制能力可能受会员状态影响

章节来源
- [backend/auth.py:40-69](file://backend/auth.py#L40-L69)

### 错误响应规范
- 成功：{"success": true, ...}
- 失败：{"success": false, "message": "..."}
- HTTP状态码：400/401/402/403/404/500

章节来源
- [backend/routers/auth.py:11-13](file://backend/routers/auth.py#L11-L13)
- [backend/routers/user.py:17-18](file://backend/routers/user.py#L17-L18)

### JSON Schema定义（节选）
- RegisterRequest
  - 字段：phone, password, code, invite_code(opt)
  - 示例路径：[backend/models.py:4-8](file://backend/models.py#L4-L8)
- LoginRequest
  - 字段：phone, password
  - 示例路径：[backend/models.py:10-12](file://backend/models.py#L10-L12)
- SendCodeRequest
  - 字段：phone
  - 示例路径：[backend/models.py:14-15](file://backend/models.py#L14-L15)
- PhoneLoginRequest
  - 字段：phone, code, invite_code(opt)
  - 示例路径：[backend/models.py:17-20](file://backend/models.py#L17-L20)
- SetPasswordRequest
  - 字段：password
  - 示例路径：[backend/models.py:22-23](file://backend/models.py#L22-L23)
- ResetPasswordConfirmRequest
  - 字段：code, password
  - 示例路径：[backend/models.py:28-30](file://backend/models.py#L28-L30)
- UpdateNicknameRequest
  - 字段：nickname
  - 示例路径：[backend/models.py:32-33](file://backend/models.py#L32-L33)
- AnalyzeRequest
  - 字段：dialogue_text, record_id(opt), resume_text(opt), project_text(opt), extra_context(opt)
  - 示例路径：[backend/models.py:35-40](file://backend/models.py#L35-L40)
- AnalyzeTextRequest
  - 字段：qa_pairs(list), extra_context(str), record_id(opt), title(str)
  - 示例路径：[backend/models.py:46-49](file://backend/models.py#L46-L49)

### 客户端集成最佳实践
- 认证
  - 在每次请求的Authorization头中携带Bearer Token。
  - Token过期时提示重新登录或刷新。
- 文件上传
  - 使用分块读取与流式写入，避免大文件内存溢出。
  - 上传前校验文件格式与大小。
- 异步任务
  - 使用task_id轮询或SSE监听进度，避免阻塞UI。
- 错误处理
  - 对401/402/403/404/500分别处理，向用户友好提示并记录日志。
- 安全
  - 生产环境务必使用HTTPS，敏感配置通过环境变量注入。
  - 避免在客户端暴露密钥与签名逻辑。