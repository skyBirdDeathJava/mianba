# 认证相关API

<cite>
**本文档引用的文件**
- [backend/routers/auth.py](file://backend/routers/auth.py)
- [backend/auth.py](file://backend/auth.py)
- [backend/services/sms_auth_service.py](file://backend/services/sms_auth_service.py)
- [backend/services/user_service.py](file://backend/services/user_service.py)
- [backend/models.py](file://backend/models.py)
- [backend/config.py](file://backend/config.py)
- [backend/mysql_config.py](file://backend/mysql_config.py)
- [backend/main.py](file://backend/main.py)
- [backend/static/test_sms.html](file://backend/static/test_sms.html)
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

面霸平台是一个基于FastAPI构建的AI面试助手应用，提供完整的面试准备和练习功能。本文件详细介绍了平台的认证相关API，包括用户注册、登录、手机验证码验证、设置密码、修改昵称、密码重置等核心功能。

认证系统采用JWT（JSON Web Token）机制进行身份验证，支持多种登录方式：
- 手机号+密码登录
- 手机号+验证码登录
- 邀请码注册
- 密码重置

系统集成了阿里云短信服务进行验证码发送和验证，同时提供了开发模式下的本地验证码功能。

## 项目结构

面霸平台采用模块化设计，认证相关的代码主要分布在以下目录：

```mermaid
graph TB
subgraph "后端架构"
A[main.py<br/>应用入口] --> B[routers/auth.py<br/>认证路由]
B --> C[services/user_service.py<br/>用户服务]
B --> D[services/sms_auth_service.py<br/>短信服务]
E[auth.py<br/>JWT认证] --> F[models.py<br/>数据模型]
G[config.py<br/>配置管理] --> H[mysql_config.py<br/>数据库配置]
C --> H
D --> G
E --> G
end
subgraph "前端集成"
I[static/test_sms.html<br/>测试页面]
end
B --> I
```

**图表来源**
- [backend/main.py:1-102](file://backend/main.py#L1-L102)
- [backend/routers/auth.py:1-53](file://backend/routers/auth.py#L1-L53)

**章节来源**
- [backend/main.py:1-102](file://backend/main.py#L1-L102)
- [backend/routers/auth.py:1-53](file://backend/routers/auth.py#L1-L53)

## 核心组件

### JWT认证机制

系统使用JWT（JSON Web Token）进行用户身份验证，采用HS256算法加密：

- **密钥配置**: 从环境变量读取，生产环境必须更改默认密钥
- **过期时间**: 7天（10080分钟）
- **令牌格式**: 包含用户ID和用户名的载荷
- **验证方式**: Bearer Token头验证

### 数据库连接

使用MySQL作为主数据库存储用户信息：

- **主机配置**: localhost:3306
- **默认数据库**: mianba
- **字符集**: utf8mb4
- **用户凭据**: root/12345678（开发环境）

### 短信服务

集成阿里云短信服务进行验证码发送和验证：

- **验证码长度**: 6位数字
- **有效期**: 5分钟
- **发送间隔**: 60秒
- **模板参数**: 包含验证码和有效期

**章节来源**
- [backend/auth.py:1-69](file://backend/auth.py#L1-L69)
- [backend/config.py:1-71](file://backend/config.py#L1-L71)
- [backend/mysql_config.py:1-9](file://backend/mysql_config.py#L1-L9)
- [backend/services/sms_auth_service.py:1-156](file://backend/services/sms_auth_service.py#L1-L156)

## 架构概览

认证系统的整体架构采用分层设计：

```mermaid
sequenceDiagram
participant Client as 客户端
participant Router as 认证路由
participant Service as 用户服务
participant SMS as 短信服务
participant DB as MySQL数据库
participant JWT as JWT认证
Client->>Router : 请求认证API
Router->>Service : 调用业务逻辑
Service->>SMS : 验证/发送验证码
SMS->>DB : 查询/更新验证码
Service->>JWT : 生成访问令牌
JWT->>DB : 验证令牌有效性
Service->>DB : 查询用户信息
DB-->>Service : 返回用户数据
Service-->>Router : 返回处理结果
Router-->>Client : 返回API响应
```

**图表来源**
- [backend/routers/auth.py:1-53](file://backend/routers/auth.py#L1-L53)
- [backend/services/user_service.py:1-648](file://backend/services/user_service.py#L1-L648)
- [backend/services/sms_auth_service.py:1-156](file://backend/services/sms_auth_service.py#L1-L156)

## 详细组件分析

### 认证路由层

认证路由层负责处理所有用户认证相关的HTTP请求，采用FastAPI框架的装饰器模式：

#### 路由注册
- **命名空间**: `/api`
- **认证中间件**: 自动注入当前用户信息
- **错误处理**: 统一的HTTP异常处理

#### 主要路由
1. **用户注册**: `/api/register`
2. **密码登录**: `/api/login`
3. **发送验证码**: `/api/send_code`
4. **手机登录**: `/api/login_by_phone`
5. **设置密码**: `/api/set_password`
6. **修改昵称**: `/api/user/nickname`
7. **重置密码发送验证码**: `/api/password/reset/send_code`
8. **重置密码确认**: `/api/password/reset/confirm`

**章节来源**
- [backend/routers/auth.py:1-53](file://backend/routers/auth.py#L1-L53)

### 用户服务层

用户服务层包含所有用户相关的业务逻辑，采用事务性操作确保数据一致性：

#### 核心功能
1. **用户注册**: 处理手机号注册、邀请码奖励、初始配额分配
2. **用户登录**: 支持密码登录和手机验证码登录
3. **密码管理**: 设置密码、重置密码
4. **用户信息**: 查询、更新用户资料
5. **配额管理**: 处理用户使用配额

#### 数据模型
```mermaid
classDiagram
class RegisterRequest {
+string phone
+string password
+string code
+string invite_code
}
class LoginRequest {
+string phone
+string password
}
class PhoneLoginRequest {
+string phone
+string code
+string invite_code
}
class SetPasswordRequest {
+string password
}
class ResetPasswordConfirmRequest {
+string code
+string password
}
class UpdateNicknameRequest {
+string nickname
}
RegisterRequest --> PhoneLoginRequest : "继承"
LoginRequest --> SetPasswordRequest : "组合"
ResetPasswordConfirmRequest --> UpdateNicknameRequest : "组合"
```

**图表来源**
- [backend/models.py:1-50](file://backend/models.py#L1-L50)

**章节来源**
- [backend/models.py:1-50](file://backend/models.py#L1-L50)
- [backend/services/user_service.py:157-236](file://backend/services/user_service.py#L157-L236)
- [backend/services/user_service.py:238-271](file://backend/services/user_service.py#L238-L271)
- [backend/services/user_service.py:369-457](file://backend/services/user_service.py#L369-L457)

### 短信认证服务

短信认证服务提供验证码的发送和验证功能，支持阿里云短信服务和开发模式：

#### 发送验证码流程
```mermaid
flowchart TD
Start([开始发送验证码]) --> CheckDevMode{"检查开发模式"}
CheckDevMode --> |是| GenDevCode["生成开发验证码"]
CheckDevMode --> |否| InitClient["初始化阿里云客户端"]
GenDevCode --> StoreDevCode["存储验证码到内存"]
InitClient --> CheckClient{"客户端初始化成功?"}
CheckClient --> |否| ReturnFalse["返回发送失败"]
CheckClient --> |是| SendSMS["调用阿里云发送接口"]
SendSMS --> CheckResult{"发送结果"}
CheckResult --> |成功| ReturnTrue["返回发送成功"]
CheckResult --> |失败| ReturnFalse
StoreDevCode --> ReturnTrue
ReturnFalse --> End([结束])
ReturnTrue --> End
```

**图表来源**
- [backend/services/sms_auth_service.py:34-96](file://backend/services/sms_auth_service.py#L34-L96)

#### 验证码验证流程
```mermaid
flowchart TD
Start([开始验证码验证]) --> CheckDevMode{"检查开发模式"}
CheckDevMode --> |是| CheckDevCode["检查开发验证码"]
CheckDevMode --> |否| InitClient["初始化阿里云客户端"]
CheckDevCode --> CheckExpire{"检查是否过期"}
CheckExpire --> |是| ReturnFalse["返回验证失败"]
CheckExpire --> |否| CheckMatch{"检查验证码匹配"}
CheckMatch --> |否| ReturnFalse
CheckMatch --> |是| ReturnTrue["返回验证成功"]
InitClient --> CheckClient{"客户端初始化成功?"}
CheckClient --> |否| ReturnFalse
CheckClient --> |是| VerifySMS["调用阿里云验证接口"]
VerifySMS --> CheckResult{"验证结果"}
CheckResult --> |通过| ReturnTrue
CheckResult --> |失败| ReturnFalse
ReturnTrue --> End([结束])
ReturnFalse --> End
```

**图表来源**
- [backend/services/sms_auth_service.py:98-155](file://backend/services/sms_auth_service.py#L98-L155)

**章节来源**
- [backend/services/sms_auth_service.py:1-156](file://backend/services/sms_auth_service.py#L1-L156)

### JWT认证中间件

JWT认证中间件提供请求级别的身份验证：

#### 认证流程
```mermaid
sequenceDiagram
participant Client as 客户端
participant Middleware as 认证中间件
participant JWT as JWT解码器
participant DB as 用户查询
participant Response as 响应
Client->>Middleware : 发送带Authorization头的请求
Middleware->>Middleware : 解析Bearer Token
Middleware->>JWT : 验证并解码令牌
JWT->>JWT : 验证签名和过期时间
JWT-->>Middleware : 返回载荷数据
Middleware->>DB : 根据用户ID查询用户信息
DB-->>Middleware : 返回用户记录
Middleware->>Middleware : 验证用户存在性
Middleware-->>Client : 继续处理请求
Middleware-->>Response : 返回401错误
```

**图表来源**
- [backend/auth.py:40-54](file://backend/auth.py#L40-L54)

**章节来源**
- [backend/auth.py:1-69](file://backend/auth.py#L1-L69)

## 依赖关系分析

认证系统的依赖关系清晰明确，采用分层架构设计：

```mermaid
graph TB
subgraph "外部依赖"
A[jose/jwt<br/>JWT库]
B[pymysql<br/>MySQL驱动]
C[fastapi<br/>Web框架]
D[dotenv<br/>环境变量]
end
subgraph "内部模块"
E[auth.py<br/>JWT认证]
F[routers/auth.py<br/>认证路由]
G[services/user_service.py<br/>用户服务]
H[services/sms_auth_service.py<br/>短信服务]
I[models.py<br/>数据模型]
J[config.py<br/>配置管理]
K[mysql_config.py<br/>数据库配置]
end
F --> G
F --> H
G --> E
G --> J
G --> K
H --> J
E --> A
G --> B
H --> B
F --> C
E --> D
```

**图表来源**
- [backend/routers/auth.py:1-53](file://backend/routers/auth.py#L1-L53)
- [backend/services/user_service.py:1-12](file://backend/services/user_service.py#L1-L12)
- [backend/services/sms_auth_service.py:1-17](file://backend/services/sms_auth_service.py#L1-L17)

### 错误处理策略

系统采用统一的错误处理机制：

| 错误类型 | HTTP状态码 | 错误信息 | 处理建议 |
|---------|-----------|---------|---------|
| 未登录 | 401 | 未登录 | 检查Authorization头格式 |
| Token无效 | 401 | Token无效或已过期 | 重新登录获取新令牌 |
| 用户不存在 | 401 | 用户不存在 | 检查用户ID有效性 |
| 手机号格式错误 | 400 | 手机号格式错误 | 验证手机号格式为11位数字 |
| 验证码错误 | 400 | 验证码错误或已过期 | 检查验证码是否正确且未过期 |
| 密码错误 | 400 | 手机号或密码错误 | 验证密码是否正确 |
| 用户已注册 | 400 | 该手机号已注册 | 使用其他手机号注册 |

**章节来源**
- [backend/auth.py:40-54](file://backend/auth.py#L40-L54)
- [backend/routers/auth.py:22-27](file://backend/routers/auth.py#L22-L27)
- [backend/services/user_service.py:163-164](file://backend/services/user_service.py#L163-L164)

## 性能考虑

### 缓存策略
系统实现了多层缓存机制以提升性能：

1. **用户信息缓存**: TTL缓存30秒，减少数据库查询
2. **配额信息缓存**: 单独的配额缓存管理
3. **自动清理**: 用户操作后自动清理相关缓存

### 数据库优化
- 使用连接池避免频繁建立连接
- 参数化查询防止SQL注入
- 适当的索引设计优化查询性能

### 短信服务优化
- 开发模式下使用内存存储减少网络开销
- 阿里云SDK错误降级到开发模式
- 60秒发送间隔限制防止滥用

## 故障排除指南

### 常见问题及解决方案

#### JWT认证问题
**问题**: 401未授权错误
**可能原因**:
- Authorization头格式不正确
- 令牌已过期
- 令牌签名无效

**解决步骤**:
1. 确认Authorization头格式为"Bearer {token}"
2. 检查令牌是否在7天有效期内
3. 验证JWT_SECRET_KEY配置正确

#### 短信验证码问题
**问题**: 验证码发送失败
**可能原因**:
- 阿里云SDK未正确配置
- AccessKey ID/Secret为空
- 短信模板配置错误

**解决步骤**:
1. 检查ALIYUN_ACCESS_KEY_ID和ALIYUN_ACCESS_KEY_SECRET
2. 验证短信模板配置
3. 查看开发模式下的验证码输出

#### 用户注册问题
**问题**: 手机号已被注册
**解决步骤**:
1. 使用其他手机号进行注册
2. 检查邀请码是否正确
3. 确认验证码验证通过

**章节来源**
- [backend/auth.py:40-54](file://backend/auth.py#L40-L54)
- [backend/services/sms_auth_service.py:40-51](file://backend/services/sms_auth_service.py#L40-L51)
- [backend/services/user_service.py:163-164](file://backend/services/user_service.py#L163-L164)

## 结论

面霸平台的认证系统采用现代化的架构设计，具有以下特点：

### 安全性
- JWT令牌机制确保会话安全
- SHA256密码哈希保护用户密码
- 多层验证防止恶意攻击
- 短信验证码提供二次验证

### 可扩展性
- 模块化设计便于功能扩展
- 分层架构支持独立维护
- 配置管理支持多环境部署

### 用户体验
- 多种登录方式满足不同需求
- 实时验证码验证提升用户体验
- 自动配额分配简化用户流程

### 最佳实践建议
1. 生产环境必须配置强密码密钥
2. 定期监控短信服务使用情况
3. 实施用户行为审计日志
4. 建立完善的错误监控机制

该认证系统为面霸平台提供了坚实的安全基础，支持平台的核心业务功能，并为未来的功能扩展奠定了良好的技术基础。