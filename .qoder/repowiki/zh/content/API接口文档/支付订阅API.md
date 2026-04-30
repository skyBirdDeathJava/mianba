# 支付订阅API

<cite>
**本文引用的文件列表**
- [payment.py](file://backend/routers/payment.py)
- [payment_service.py](file://backend/services/payment_service.py)
- [config.py](file://backend/config.py)
- [product_service.py](file://backend/services/product_service.py)
- [quota_service.py](file://backend/services/quota_service.py)
- [constants.py](file://backend/services/constants.py)
- [db_operations.py](file://backend/db_operations.py)
- [schema.sql](file://backend/migrations/schema.sql)
- [auth.py](file://backend/auth.py)
- [main.py](file://backend/main.py)
</cite>

## 目录
1. [简介](#简介)
2. [项目结构](#项目结构)
3. [核心组件](#核心组件)
4. [架构概览](#架构概览)
5. [详细组件分析](#详细组件分析)
6. [依赖关系分析](#依赖关系分析)
7. [性能考虑](#性能考虑)
8. [故障排查指南](#故障排查指南)
9. [结论](#结论)
10. [附录](#附录)

## 简介
本文件为面霸平台的支付订阅API提供完整接口文档，覆盖商品查询、订单创建、支付处理、回调通知、订单状态查询等核心能力；同时说明会员套餐定价策略、支付方式选择、优惠券使用规则、与第三方支付网关的集成方式、回调验证机制与安全防护措施，并给出订单生命周期管理、支付状态同步、异常处理流程以及退款政策、订单取消与重复支付防护等业务逻辑建议。文档面向开发者与产品运营人员，既提供技术细节也强调可操作性与安全性。

## 项目结构
支付相关功能主要由以下模块构成：
- 路由层：提供REST接口，负责参数校验、鉴权与调用服务层
- 服务层：封装订单创建、支付回调处理、签名生成与验证、权益发放等业务逻辑
- 配置层：集中管理第三方支付网关参数与会员套餐配置
- 数据层：订单、商品、会员计划、用户配额明细等数据模型与数据库操作
- 安全层：JWT鉴权、回调签名验证、防重放与防篡改

```mermaid
graph TB
Client["客户端"] --> API["FastAPI 路由层<br/>payment.py"]
API --> Service["支付服务层<br/>payment_service.py"]
Service --> Config["配置中心<br/>config.py"]
Service --> Product["商品服务<br/>product_service.py"]
Service --> Quota["配额服务<br/>quota_service.py"]
Service --> DB["数据库操作<br/>db_operations.py"]
Service --> Third["第三方支付网关<br/>ZPay"]
API --> Auth["鉴权中间件<br/>auth.py"]
```

图表来源
- [payment.py:1-139](file://backend/routers/payment.py#L1-L139)
- [payment_service.py:1-134](file://backend/services/payment_service.py#L1-L134)
- [config.py:52-58](file://backend/config.py#L52-L58)
- [product_service.py:43-57](file://backend/services/product_service.py#L43-L57)
- [quota_service.py:522-550](file://backend/services/quota_service.py#L522-L550)
- [db_operations.py:12-43](file://backend/db_operations.py#L12-L43)
- [auth.py:40-54](file://backend/auth.py#L40-L54)

章节来源
- [payment.py:1-139](file://backend/routers/payment.py#L1-L139)
- [main.py:34-47](file://backend/main.py#L34-L47)

## 核心组件
- 支付路由与接口
  - 订单创建：支持指定商品与支付方式，返回支付二维码URL
  - 订单查询：按订单ID查询，支持分页与排序
  - 支付发起：对未支付订单复用原订单号发起支付
  - 回调通知：接收第三方支付网关回调，进行签名验证与状态同步
- 支付服务
  - 订单创建与落库、支付请求构造与签名、回调签名验证、订单状态更新与权益发放
- 商品与会员
  - 商品与会员套餐数据初始化、查询与校验
- 配额与权益
  - 会员权益发放、配额明细与汇总、周使用次数控制
- 配置与安全
  - 第三方支付网关参数、JWT密钥与算法、回调URL、支付方式枚举

章节来源
- [payment.py:19-139](file://backend/routers/payment.py#L19-L139)
- [payment_service.py:11-134](file://backend/services/payment_service.py#L11-L134)
- [product_service.py:31-57](file://backend/services/product_service.py#L31-L57)
- [quota_service.py:522-550](file://backend/services/quota_service.py#L522-L550)
- [config.py:52-65](file://backend/config.py#L52-L65)
- [auth.py:40-54](file://backend/auth.py#L40-L54)

## 架构概览
支付流程从客户端发起订单创建开始，服务层完成订单落库与第三方支付请求，随后由第三方网关返回支付二维码或直接完成支付。支付完成后，第三方网关回调服务端，服务端进行签名验证与状态同步，最终发放会员权益。

```mermaid
sequenceDiagram
participant C as "客户端"
participant R as "支付路由<br/>payment.py"
participant S as "支付服务<br/>payment_service.py"
participant P as "商品服务<br/>product_service.py"
participant Q as "配额服务<br/>quota_service.py"
participant D as "数据库<br/>db_operations.py"
participant Z as "第三方支付网关<br/>ZPay"
C->>R : POST /api/create_order
R->>S : create_order(user_id, product_id, payment_type, ip, quantity)
S->>P : get_product(product_id)
S->>D : insert orders
S->>Z : 发起支付请求(含签名)
Z-->>S : 返回支付链接/二维码
S-->>R : 返回支付二维码URL
R-->>C : 成功响应
Z-->>R : GET/POST /api/payment/callback
R->>S : process_payment_callback(params)
S->>S : verify_sign_zpay(params)
S->>D : update orders status=paid
S->>Q : grant_user_benefits(user_id, product_id, order_id, quantity)
S-->>R : 返回success
R-->>Z : success
```

图表来源
- [payment.py:19-139](file://backend/routers/payment.py#L19-L139)
- [payment_service.py:11-134](file://backend/services/payment_service.py#L11-L134)
- [product_service.py:43-45](file://backend/services/product_service.py#L43-L45)
- [quota_service.py:522-550](file://backend/services/quota_service.py#L522-L550)
- [db_operations.py:12-43](file://backend/db_operations.py#L12-L43)

## 详细组件分析

### 接口定义与参数说明
- 订单创建
  - 方法：POST
  - 路径：/api/create_order
  - 请求体字段：
    - product_type：商品类型（保留字段）
    - product_id：商品ID
    - payment_type：支付方式（支付宝：alipay；微信：wxpay）
    - quantity：购买数量，默认1
  - 响应：包含订单ID与支付二维码URL
- 订单查询
  - 方法：GET
  - 路径：/api/order/{order_id}
  - 权限：仅订单所属用户可查询
  - 响应：订单详情
- 订单列表
  - 方法：GET
  - 路径：/api/orders
  - 权限：当前用户
  - 响应：按创建时间倒序的订单列表
- 支付发起
  - 方法：POST
  - 路径：/api/order/{order_id}/pay
  - 请求体字段：payment_type（必填）
  - 权限：仅订单所属用户且状态为待支付
  - 响应：支付二维码URL
- 回调通知
  - 方法：GET/POST
  - 路径：/api/payment/callback
  - 参数：根据请求类型解析查询参数或表单/JSON
  - 响应：success（文本）

章节来源
- [payment.py:19-139](file://backend/routers/payment.py#L19-L139)

### 订单生命周期与状态流转
- 创建：订单落库，状态为pending
- 支付：调用第三方支付网关，返回支付二维码
- 回调：第三方网关回调，服务端验证签名与状态，更新为paid
- 权益：发放会员权益（如适用），更新用户配额与会员状态
- 查询：支持按ID与用户维度查询，支持列表与排序

```mermaid
stateDiagram-v2
[*] --> 待支付
待支付 --> 已支付 : "回调验证通过"
已支付 --> 已完成 : "权益发放完成"
已支付 --> 待支付 : "回调验证失败幂等处理"
```

图表来源
- [payment_service.py:119-133](file://backend/services/payment_service.py#L119-L133)
- [quota_service.py:522-550](file://backend/services/quota_service.py#L522-L550)

### 商品与会员套餐定价策略
- 商品类型与价格
  - 复盘类：按次数计价，如“高级复盘”、“深度复盘”、“精选5次复盘”等
  - 模拟面试类：按次数计价，如“模拟体验”、“进阶5次模拟”、“精英10次模拟”
  - 套餐组合：如“初试锋芒”、“实力进阶”、“王者之路”，包含复盘与模拟次数
  - 会员套餐：月卡、季卡、年卡、终身卡，按周期与周限额设置
- 会员套餐配置
  - 月卡：30天，每周复盘/模拟各1次，最大时长120分钟
  - 季卡：90天，每周复盘/模拟各2次，最大时长120分钟
  - 年卡：365天，每周复盘/模拟各3次，最大时长120分钟
  - 终身卡：无到期，每周复盘/模拟各3次，最大时长120分钟
- 价格与有效期
  - 价格在商品表中定义，有效期expire_days用于复盘/模拟次数的过期控制
  - 会员套餐通过membership_plans表定义周期与周限额

章节来源
- [product_service.py:6-29](file://backend/services/product_service.py#L6-L29)
- [schema.sql:51-82](file://backend/migrations/schema.sql#L51-L82)

### 支付方式选择与回调处理
- 支付方式
  - 支付宝：alipay
  - 微信：wxpay
- 回调处理
  - 支持GET与POST两种方式，自动解析查询参数、表单或JSON
  - 回调参数包括订单号、流水号、金额、交易状态等
  - 服务端进行签名验证与状态判断，确保交易成功后更新订单状态并发放权益
  - 即使业务处理失败，仍返回success以避免第三方网关无限重试

章节来源
- [payment.py:36-82](file://backend/routers/payment.py#L36-L82)
- [payment_service.py:103-133](file://backend/services/payment_service.py#L103-L133)

### 回调验证机制与安全防护
- 签名验证
  - 服务端使用MD5对回调参数进行签名计算并与回调参数中的sign对比
  - 排除sign与sign_type字段参与签名计算，拼接顺序按参数名升序
- 防重放与幂等
  - 已支付订单直接返回成功，避免重复发放权益
  - 回调失败时仍返回success，防止第三方网关持续重试
- 认证与授权
  - 所有受保护接口均依赖JWT鉴权，缺失或无效Token将拒绝访问

章节来源
- [payment_service.py:86-101](file://backend/services/payment_service.py#L86-L101)
- [auth.py:40-54](file://backend/auth.py#L40-L54)

### 订单状态查询与同步
- 单笔查询：按订单ID查询，校验归属用户
- 列表查询：按用户维度查询，按创建时间倒序
- 支付状态同步：回调完成后订单状态更新为paid，前端轮询或收到回调后刷新状态

章节来源
- [payment.py:27-89](file://backend/routers/payment.py#L27-L89)
- [payment_service.py:75-84](file://backend/services/payment_service.py#L75-L84)

### 优惠券使用规则
- 当前实现未发现优惠券相关字段或逻辑
- 若需接入优惠券，建议在订单表新增coupon_id与折扣金额字段，并在支付服务中增加优惠券校验与抵扣逻辑

章节来源
- [schema.sql:139-160](file://backend/migrations/schema.sql#L139-L160)

### 退款政策、订单取消与重复支付防护
- 退款政策
  - 未实现退款接口与退款状态管理，建议在订单表新增refund_status与refund_amount字段，并在支付服务中增加退款流程与状态同步
- 订单取消
  - 未实现订单取消接口，可在订单状态为pending时允许取消并回滚权益
- 重复支付防护
  - 已支付订单直接返回成功，避免重复发放权益
  - 回调失败仍返回success，防止第三方网关重试导致重复处理

章节来源
- [payment_service.py:119-133](file://backend/services/payment_service.py#L119-L133)

### 支付安全最佳实践与合规性
- 网关参数管理
  - 使用环境变量管理ZPay的PID、KEY、API_URL、回调URL等敏感信息
- 签名算法
  - 使用MD5签名，确保回调参数完整性与真实性
- 传输安全
  - 建议启用HTTPS，避免回调明文传输
- 日志与监控
  - 对回调参数、签名验证过程与异常进行日志记录，便于审计与排障
- 合规要求
  - 严格遵守支付网关的合规要求，确保回调地址与签名规则符合规范

章节来源
- [config.py:52-58](file://backend/config.py#L52-L58)
- [payment_service.py:86-101](file://backend/services/payment_service.py#L86-L101)

## 依赖关系分析
支付模块内部依赖关系如下：

```mermaid
graph TB
R["支付路由<br/>payment.py"] --> S["支付服务<br/>payment_service.py"]
S --> Cfg["配置中心<br/>config.py"]
S --> P["商品服务<br/>product_service.py"]
S --> Q["配额服务<br/>quota_service.py"]
S --> D["数据库操作<br/>db_operations.py"]
R --> A["鉴权中间件<br/>auth.py"]
```

图表来源
- [payment.py:1-10](file://backend/routers/payment.py#L1-L10)
- [payment_service.py:1-9](file://backend/services/payment_service.py#L1-L9)
- [config.py:52-58](file://backend/config.py#L52-L58)
- [product_service.py:43-45](file://backend/services/product_service.py#L43-L45)
- [quota_service.py:522-550](file://backend/services/quota_service.py#L522-L550)
- [db_operations.py:12-43](file://backend/db_operations.py#L12-L43)
- [auth.py:40-54](file://backend/auth.py#L40-L54)

## 性能考虑
- 缓存与索引
  - 配额查询使用TTL缓存装饰器，减少频繁查询数据库
  - 订单表、用户表、商品表等关键表建立索引，提升查询效率
- 异步与超时
  - 支付请求设置超时，避免阻塞线程
- 幂等设计
  - 回调处理幂等，避免重复发放权益

章节来源
- [quota_service.py:9-34](file://backend/services/quota_service.py#L9-L34)
- [schema.sql:139-160](file://backend/migrations/schema.sql#L139-L160)
- [payment.py:128-138](file://backend/routers/payment.py#L128-L138)

## 故障排查指南
- 回调签名失败
  - 检查回调参数是否包含sign与sign_type
  - 确认签名算法与参数排序规则一致
- 订单状态未更新
  - 检查回调是否正确返回success
  - 确认订单状态为pending且存在
- 支付失败
  - 检查支付网关返回码与消息
  - 确认签名参数与金额格式正确
- 权益未发放
  - 检查商品类型与权益发放逻辑
  - 确认订单状态为paid且未重复处理

章节来源
- [payment_service.py:103-133](file://backend/services/payment_service.py#L103-L133)
- [payment.py:68-81](file://backend/routers/payment.py#L68-L81)

## 结论
面霸平台的支付订阅API围绕订单生命周期与第三方支付网关回调构建，具备完善的签名验证与幂等处理机制。商品与会员套餐数据模型清晰，权益发放逻辑完善。建议后续补充退款、订单取消与优惠券功能，并强化HTTPS与日志监控，以满足更严格的合规与运维需求。

## 附录

### 数据模型与字段说明
- 订单表（orders）
  - 字段：order_id、user_id、product_id、product_type、product_name、quantity、amount、status、payment_type、client_ip、created_at、updated_at、paid_at
  - 索引：order_id、user_id、status
- 商品表（products）
  - 字段：product_id、name、type、price、times、max_duration、expire_days、review_times、mock_times、plan_id
  - 索引：product_id、type
- 会员套餐表（membership_plans）
  - 字段：plan_id、name、duration_days、review_weekly、mock_weekly、max_duration
  - 索引：plan_id
- 用户配额明细表（user_quota_items）
  - 字段：uuid、user_id、quota_type、source、remaining、expires_at、created_at、order_id、max_duration、level、can_export、no_watermark、copy_allowed、priority、history_keep_months、product_id
  - 索引：uuid、user_id、quota_type、expires_at
- 用户会员关系表（user_membership）
  - 字段：user_id、plan_id、expire_at、week_start、review_used_week、mock_used_week、created_at、updated_at
  - 索引：user_id、plan_id

章节来源
- [schema.sql:51-160](file://backend/migrations/schema.sql#L51-L160)