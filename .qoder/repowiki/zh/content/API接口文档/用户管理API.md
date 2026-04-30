# 用户管理API

<cite>
**本文档引用的文件**
- [backend/routers/user.py](file://backend/routers/user.py)
- [backend/services/user_service.py](file://backend/services/user_service.py)
- [backend/auth.py](file://backend/auth.py)
- [backend/services/quota_service.py](file://backend/services/quota_service.py)
- [backend/services/product_service.py](file://backend/services/product_service.py)
- [backend/database.py](file://backend/database.py)
- [backend/db_operations.py](file://backend/db_operations.py)
- [backend/config.py](file://backend/config.py)
- [backend/main.py](file://backend/main.py)
</cite>

## 目录
1. [简介](#简介)
2. [项目结构](#项目结构)
3. [核心组件](#核心组件)
4. [架构概览](#架构概览)
5. [详细API文档](#详细api文档)
6. [依赖关系分析](#依赖关系分析)
7. [性能考虑](#性能考虑)
8. [故障排除指南](#故障排除指南)
9. [结论](#结论)

## 简介

面霸平台的用户管理API提供了完整的用户信息管理功能，包括用户资料查询、更新、头像上传、邀请奖励、配额管理和权限状态查询等核心功能。该系统采用FastAPI框架构建，使用JWT进行身份验证，MySQL作为主要数据存储，并集成了多种第三方服务如火山引擎ASR、TOS存储等。

## 项目结构

面霸平台采用分层架构设计，主要分为以下层次：

```mermaid
graph TB
subgraph "表现层"
API[用户管理API]
Auth[认证中间件]
end
subgraph "业务逻辑层"
UserService[用户服务]
QuotaService[配额服务]
ProductService[产品服务]
end
subgraph "数据访问层"
DB[数据库操作]
Config[配置管理]
end
subgraph "外部服务"
TOS[TOS存储服务]
ASR[火山引擎ASR]
SMS[短信服务]
end
API --> Auth
API --> UserService
API --> QuotaService
API --> ProductService
UserService --> DB
QuotaService --> DB
ProductService --> DB
DB --> Config
UserService --> TOS
UserService --> ASR
UserService --> SMS
```

**图表来源**
- [backend/routers/user.py:1-271](file://backend/routers/user.py#L1-L271)
- [backend/services/user_service.py:1-648](file://backend/services/user_service.py#L1-L648)
- [backend/auth.py:1-69](file://backend/auth.py#L1-L69)

**章节来源**
- [backend/main.py:1-102](file://backend/main.py#L1-L102)
- [backend/routers/user.py:1-271](file://backend/routers/user.py#L1-L271)

## 核心组件

### 用户管理路由器
用户管理API通过FastAPI路由器提供RESTful接口，包含以下核心功能：
- 用户信息查询和更新
- 邀请奖励系统
- 背景资料上传和文本提取
- 配额和权限查询
- 统计数据分析

### 用户服务层
用户服务封装了所有用户相关的业务逻辑，包括：
- 用户信息的增删改查
- 密码管理和安全验证
- 邀请码生成和管理
- 登录统计和行为追踪
- 缓存管理和性能优化

### 配额管理系统
系统实现了复杂的配额管理机制：
- 多级别配额（Premium/Basic）
- 过期时间管理
- 会员计划集成
- 权限控制（导出、复制等）

**章节来源**
- [backend/routers/user.py:14-271](file://backend/routers/user.py#L14-L271)
- [backend/services/user_service.py:273-648](file://backend/services/user_service.py#L273-L648)
- [backend/services/quota_service.py:258-701](file://backend/services/quota_service.py#L258-L701)

## 架构概览

系统采用MVC架构模式，结合服务层设计模式：

```mermaid
sequenceDiagram
participant Client as 客户端
participant Router as 用户路由器
participant Auth as 认证服务
participant Service as 用户服务
participant DB as 数据库
Client->>Router : GET /api/user/info
Router->>Auth : get_current_user()
Auth->>Auth : 验证JWT令牌
Auth-->>Router : 返回用户信息
Router->>Service : get_user_info(user_id)
Service->>DB : 查询用户数据
DB-->>Service : 返回用户详情
Service-->>Router : 格式化用户信息
Router-->>Client : JSON响应
Note over Client,DB : 用户认证流程
```

**图表来源**
- [backend/auth.py:40-54](file://backend/auth.py#L40-L54)
- [backend/routers/user.py:14-20](file://backend/routers/user.py#L14-L20)
- [backend/services/user_service.py:273-315](file://backend/services/user_service.py#L273-L315)

### 数据流图

```mermaid
flowchart TD
Request[HTTP请求] --> Auth[JWT认证]
Auth --> Valid{认证有效?}
Valid --> |否| Error[401 Unauthorized]
Valid --> |是| Router[路由分发]
Router --> Service[业务服务]
Service --> Cache{缓存命中?}
Cache --> |是| Return[直接返回]
Cache --> |否| DB[数据库查询]
DB --> Transform[数据转换]
Transform --> CacheStore[写入缓存]
CacheStore --> Return
Return --> Response[HTTP响应]
```

**图表来源**
- [backend/auth.py:40-54](file://backend/auth.py#L40-L54)
- [backend/services/user_service.py:16-42](file://backend/services/user_service.py#L16-L42)

## 详细API文档

### 用户信息查询

#### 接口定义
- **URL**: `/api/user/info`
- **方法**: GET
- **认证**: 需要JWT令牌
- **功能**: 获取当前用户的完整信息

#### 请求参数
- **头部参数**:
  - Authorization: Bearer {jwt_token}

#### 响应格式
```json
{
  "success": true,
  "user": {
    "user_id": "string",
    "username": "string",
    "nickname": "string",
    "phone": "string",
    "phone_raw": "string",
    "has_password": false,
    "avatar": "",
    "membership_type": "string",
    "total_analyzes": 0,
    "total_audio_seconds": 0,
    "created_at": "string",
    "invite_code": "string",
    "invite_count": 0,
    "invite_bonus": 0,
    "cocoa_beans": 0,
    "signed_days": [],
    "last_sign_date": "string",
    "consecutive_days": 0,
    "review_quota": 0,
    "mock_quota": 0,
    "membership_plan": "string",
    "membership_expire_at": "string"
  }
}
```

#### 业务逻辑
1. 通过JWT令牌获取当前用户ID
2. 查询用户基本信息和统计数据
3. 合并配额和会员信息
4. 返回格式化的用户数据

**章节来源**
- [backend/routers/user.py:14-20](file://backend/routers/user.py#L14-L20)
- [backend/services/user_service.py:273-315](file://backend/services/user_service.py#L273-L315)

### 用户资料更新

#### 接口定义
- **URL**: `/api/user/profile`
- **方法**: PUT
- **认证**: 需要JWT令牌
- **功能**: 更新用户昵称或头像

#### 请求参数
- **查询参数**:
  - nickname: string (可选) - 新昵称
  - avatar: string (可选) - 头像URL

#### 响应格式
```json
{
  "success": true,
  "message": "资料更新成功"
}
```

#### 业务逻辑
1. 验证JWT令牌获取用户ID
2. 更新昵称或头像字段
3. 清除相关缓存
4. 返回成功响应

**章节来源**
- [backend/routers/user.py:22-25](file://backend/routers/user.py#L22-L25)
- [backend/services/user_service.py:317-325](file://backend/services/user_service.py#L317-L325)

### 邀请奖励查询

#### 接口定义
- **URL**: `/api/user/invite_info`
- **方法**: GET
- **认证**: 需要JWT令牌
- **功能**: 查询邀请奖励相关信息

#### 请求参数
- **头部参数**:
  - Authorization: Bearer {jwt_token}

#### 响应格式
```json
{
  "success": true,
  "invite_code": "string",
  "invite_count": 0,
  "invite_bonus": 0,
  "review_quota": 0,
  "next_tier": {
    "target": 0,
    "reward": 0,
    "remaining": 0,
    "progress_percent": 0
  },
  "saved_money": 0
}
```

#### 邀请奖励等级
系统支持三级邀请奖励制度：
- **Level 1**: 邀请5人，奖励1次复盘
- **Level 2**: 邀请10人，奖励2次复盘  
- **Level 3**: 邀请15人，奖励3次复盘

#### 业务逻辑
1. 获取用户邀请统计信息
2. 计算当前进度和剩余目标
3. 计算节省金额（按9.9元/次估算）
4. 返回完整的邀请奖励信息

**章节来源**
- [backend/routers/user.py:46-87](file://backend/routers/user.py#L46-L87)

### 背景资料上传

#### 接口定义
- **URL**: `/api/upload_background`
- **方法**: POST
- **认证**: 需要JWT令牌
- **功能**: 上传简历或项目资料并提取文本

#### 请求参数
- **头部参数**:
  - Authorization: Bearer {jwt_token}
- **表单参数**:
  - file: UploadFile - 上传的文件
  - doc_type: string (可选，默认: resume) - 文档类型

#### 文件格式支持
- **简历 (resume)**: PDF, JPG, JPEG, PNG
- **项目/工作经历**: PDF, JPG, JPEG, PNG, TXT

#### 响应格式
```json
{
  "success": true,
  "extracted_length": 0,
  "doc_type": "string",
  "preview": "string"
}
```

#### 业务逻辑
1. 验证文件格式和大小
2. 保存到临时目录
3. 调用OCR服务提取文本
4. 保存到数据库
5. 记录使用日志
6. 返回提取结果

**章节来源**
- [backend/routers/user.py:121-199](file://backend/routers/user.py#L121-L199)

### 用户配额查询

#### 接口定义
- **URL**: `/api/user/quotas`
- **方法**: GET
- **认证**: 需要JWT令牌
- **功能**: 获取用户基础配额信息

#### 请求参数
- **头部参数**:
  - Authorization: Bearer {jwt_token}

#### 响应格式
```json
{
  "success": true,
  "review_quota": 0,
  "review_quota_expire": null,
  "mock_quota": 0,
  "mock_quota_expire": null,
  "membership": {
    "plan_id": "string",
    "expire_at": "string",
    "review_used_week": 0,
    "mock_used_week": 0
  }
}
```

**章节来源**
- [backend/routers/user.py:201-218](file://backend/routers/user.py#L201-L218)

### 配额详细信息

#### 接口定义
- **URL**: `/api/user/quotas_detail`
- **方法**: GET
- **认证**: 需要JWT令牌
- **功能**: 获取详细的配额使用情况

#### 请求参数
- **头部参数**:
  - Authorization: Bearer {jwt_token}

#### 响应格式
```json
{
  "success": true,
  "review_premium": 0,
  "review_basic": 0,
  "mock_premium": 0,
  "mock_basic": 0,
  "membership": {
    "plan_id": "string",
    "expire_at": "string",
    "review_weekly_left": 0,
    "mock_weekly_left": 0
  }
}
```

**章节来源**
- [backend/routers/user.py:220-248](file://backend/routers/user.py#L220-L248)

### 权限状态查询

#### 接口定义
- **URL**: `/api/user/permissions`
- **方法**: GET
- **认证**: 需要JWT令牌
- **功能**: 查询用户权限状态

#### 请求参数
- **头部参数**:
  - Authorization: Bearer {jwt_token}

#### 响应格式
```json
{
  "success": true,
  "can_export": false,
  "can_copy": false
}
```

#### 权限类型
- **导出权限 (can_export)**: 允许导出分析报告
- **复制权限 (can_copy)**: 允许复制分析内容

**章节来源**
- [backend/routers/user.py:250-258](file://backend/routers/user.py#L250-L258)

### 配额项目查询

#### 接口定义
- **URL**: `/api/user/quota_items`
- **方法**: GET
- **认证**: 需要JWT令牌
- **功能**: 获取用户的所有配额项目明细

#### 请求参数
- **头部参数**:
  - Authorization: Bearer {jwt_token}

#### 响应格式
```json
{
  "success": true,
  "items": [
    {
      "product_id": "string",
      "product_name": "string",
      "source": "string",
      "level": "string",
      "review_times": 0,
      "mock_times": 0,
      "duration_text": "string",
      "expires_at": "string",
      "badges": []
    }
  ]
}
```

**章节来源**
- [backend/routers/user.py:260-265](file://backend/routers/user.py#L260-L265)

### 用户统计查询

#### 接口定义
- **URL**: `/api/user/stats`
- **方法**: GET
- **认证**: 需要JWT令牌
- **功能**: 获取用户使用统计信息

#### 请求参数
- **头部参数**:
  - Authorization: Bearer {jwt_token}

#### 响应格式
```json
{
  "success": true,
  "total_optimizations": 0,
  "saved_hours": 0,
  "total_mock_simulations": 0,
  "weekly_review": [],
  "weekly_mock": []
}
```

**章节来源**
- [backend/routers/user.py:267-271](file://backend/routers/user.py#L267-L271)

## 依赖关系分析

### 组件依赖图

```mermaid
graph TB
subgraph "用户管理API"
UserRouter[用户路由器]
AuthMiddleware[认证中间件]
end
subgraph "服务层"
UserService[用户服务]
QuotaService[配额服务]
ProductService[产品服务]
BackgroundService[背景服务]
TOS[对象存储服务]
SMSService[短信服务]
end
subgraph "数据层"
MySQL[MySQL数据库]
DBOps[数据库操作]
Config[配置管理]
end
UserRouter --> AuthMiddleware
UserRouter --> UserService
UserRouter --> QuotaService
UserRouter --> ProductService
UserService --> MySQL
QuotaService --> MySQL
ProductService --> MySQL
BackgroundService --> TOS
UserService --> SMSService
UserService --> DBOps
DBOps --> Config
MySQL --> Config
```

**图表来源**
- [backend/routers/user.py:1-271](file://backend/routers/user.py#L1-L271)
- [backend/services/user_service.py:1-648](file://backend/services/user_service.py#L1-L648)
- [backend/services/quota_service.py:1-701](file://backend/services/quota_service.py#L1-L701)

### 关键依赖关系

#### 认证依赖
- **JWT令牌**: 用于用户身份验证
- **用户ID**: 从令牌中提取的用户标识符
- **权限验证**: 基于用户角色的访问控制

#### 数据依赖
- **MySQL连接**: 使用pymysql进行数据库操作
- **JSON序列化**: 自动处理复杂数据类型的存储
- **事务管理**: 确保数据一致性

#### 外部服务依赖
- **TOS存储**: 对象存储服务用于文件管理
- **火山引擎**: ASR语音识别服务
- **短信服务**: 用户验证和通知

**章节来源**
- [backend/auth.py:19-54](file://backend/auth.py#L19-L54)
- [backend/database.py:5-27](file://backend/database.py#L5-L27)
- [backend/services/user_service.py:57-58](file://backend/services/user_service.py#L57-L58)

## 性能考虑

### 缓存策略
系统实现了多层次的缓存机制：

#### TTL缓存装饰器
- **缓存时间**: 30秒
- **适用场景**: 用户信息和统计数据
- **自动清理**: 过期自动失效

#### 缓存清理机制
- **用户操作**: 更新用户信息时清除相关缓存
- **配额变更**: 自动同步缓存状态
- **批量清理**: 支持按用户ID清理特定缓存

### 数据库优化
- **连接池**: 使用上下文管理器确保连接正确关闭
- **批量操作**: 支持批量插入和更新
- **索引优化**: 关键查询字段建立适当索引

### 性能监控
- **查询统计**: 记录数据库操作耗时
- **缓存命中率**: 监控缓存效果
- **异常处理**: 详细的错误日志记录

**章节来源**
- [backend/services/user_service.py:16-42](file://backend/services/user_service.py#L16-L42)
- [backend/services/quota_service.py:9-34](file://backend/services/quota_service.py#L9-L34)

## 故障排除指南

### 常见错误及解决方案

#### 认证相关错误
- **401 未登录**: 检查Authorization头部格式
- **401 Token无效**: 重新登录获取新令牌
- **404 用户不存在**: 验证用户ID有效性

#### 数据库错误
- **连接失败**: 检查MySQL配置和网络连接
- **查询超时**: 优化SQL查询或增加索引
- **数据不一致**: 检查事务处理逻辑

#### 文件上传错误
- **格式不支持**: 确认文件扩展名在允许列表内
- **保存失败**: 检查磁盘空间和权限
- **OCR提取失败**: 验证文件质量和格式

### 调试建议
1. **启用详细日志**: 在开发环境开启详细错误信息
2. **缓存调试**: 使用缓存清理功能重置状态
3. **数据库检查**: 定期检查表结构和索引状态
4. **外部服务监控**: 监控第三方服务的可用性和性能

**章节来源**
- [backend/routers/user.py:17-18](file://backend/routers/user.py#L17-L18)
- [backend/services/user_service.py:44-55](file://backend/services/user_service.py#L44-L55)

## 结论

面霸平台的用户管理API提供了完整而强大的用户管理功能，具有以下特点：

### 技术优势
- **模块化设计**: 清晰的分层架构便于维护和扩展
- **安全性**: 完善的认证授权机制和数据保护
- **性能优化**: 多层次缓存和数据库优化
- **可扩展性**: 插件化的服务架构支持功能扩展

### 功能完整性
- **用户管理**: 从基础信息到高级权限的全面管理
- **配额系统**: 灵活的配额管理和使用追踪
- **数据分析**: 详细的使用统计和趋势分析
- **集成能力**: 与多种第三方服务的无缝集成

### 最佳实践
- **安全第一**: 严格的身份验证和权限控制
- **性能优先**: 智能缓存和数据库优化
- **用户体验**: 直观的API设计和错误处理
- **可维护性**: 清晰的代码结构和文档

该系统为面霸平台提供了坚实的技术基础，能够支持平台的持续发展和功能扩展需求。