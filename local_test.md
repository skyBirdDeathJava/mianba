# 面吧 (Mianba) 本地测试计划 & 测试用例

> **项目阶段**: MVP（最小可行产品）
> **测试策略**: 核心功能优先，边发版边迭代
> **优先级定义**: P0（阻塞发版）> P1（高优）> P2（常规）> P3（低优）
> **测试范围**: 本地环境全量功能回归 + 边界场景覆盖

---

## 一、测试总览

### 1.1 测试目标

| 维度 | 目标 |
|------|------|
| **功能正确性** | 所有 P0 功能主流程 100% 通过，无严重/阻塞缺陷 |
| **边界覆盖** | 核心模块边界测试覆盖 ≥ 90%，如配额为0、金额边界、文件大小极限等 |
| **异常处理** | 所有 API 在非法输入/鉴权失败/余额不足等场景下返回合理的错误码和提示 |
| **数据一致性** | 支付回调、配额扣减/发放、面豆变动等关键操作保证最终一致性 |
| **本地可运行** | 后端服务启动无误，前端页面正常渲染，API 联通 |

### 1.2 测试环境

| 项目 | 配置 |
|------|------|
| **后端服务** | `uvicorn main:app --reload`，默认 `http://localhost:8000` |
| **数据库** | SQLite (`mianba.db`)，位于 `backend/` 目录下 |
| **前端页面** | 静态 HTML，通过 FastAPI 挂载，访问 `http://localhost:8000/{page_name}.html` |
| **测试工具** | 浏览器 DevTools (Network/Console)、Postman / curl、Python unittest/pytest |
| **依赖服务** | 阿里云 SMS（需有效配置）、ZPay 易支付（需沙箱）、DeepSeek / 豆包 LLM API |

### 1.3 缺陷分级标准

| 级别 | 标签 | 定义 | 处理要求 |
|------|------|------|----------|
| **P0-S0 阻塞** | `blocker` | 核心流程无法走通，数据丢失/错乱，支付异常 | **立即修复，阻塞发版** |
| **P0-S1 严重** | `critical` | 功能不可用，但可绕过；严重性能问题 | **当天修复** |
| **P1-S2 主要** | `major` | 功能可用但体验差，边界条件未处理 | **发版前修复** |
| **P2-S3 次要** | `minor` | UI 瑕疵，非关键路径的小问题 | **记录排期修复** |
| **P3-S4 建议** | `suggestion` | 优化建议，体验提升 | **迭代中处理** |

---

## 二、测试范围与策略

### 2.1 本轮测试范围（MVP 核心功能）

| 优先级 | 模块 | 包含内容 |
|--------|------|----------|
| **P0** | 智能复盘 | 上传录音/文本复盘、AI 评分、历史记录、异步处理 |
| **P0** | AI 模拟面试 | 创建会话、多轮问答、评分反馈、报表生成、语音/视频上传 |
| **P0** | 支付 | 创建订单、ZPay 回调、订单状态流转、商品套餐 |
| **P0** | 简历评估 | PDF 上传、OCR/文本提取、AI 分析、历史记录 |
| **P0** | 配额发放 | 注册赠送、购买发放、兑换发放、过期清理 |
| **P0** | 权益/会员 | 会员日配额、权限校验（导出/复制/水印） |
| **P0** | 登录注册 | 手机验证码、JWT 认证、Token 刷新、密码管理 |
| **P1** | 签到 | 每日签到、面豆奖励、连续签到 |
| **P1** | 面豆兑换 | 面豆 -> 配额兑换、余额校验、记录查询 |
| **P1** | 收藏 | 收藏/取消、列表查询 |
| **P1** | 订单查询 | 历史订单、订单详情 |
| **P2** | 意见反馈 | 提交反馈、反馈列表 |
| **P2** | 活动福利 | 活动列表、领取福利 |
| **P2** | 用户信息 | 昵称修改、个人信息展示 |

### 2.2 测试策略

```
功能测试: 100% API 端点覆盖 + 前端主流程冒烟
边界测试: 配额边界、金额边界、文件大小/格式边界、时间边界
异常测试: 鉴权失败、参数非法、服务不可用、网络超时
数据测试: 订单状态转换一致、配额扣发原子性、面豆余额正确
兼容测试: Chrome/Firefox/Edge 最新版，移动端响应式（简要）
```

---

## 三、本地测试执行流程

### 3.1 前置准备

```bash
# 1. 启动后端服务
cd e:\trae_project\mianba\backend
uvicorn main:app --reload --host 0.0.0.0 --port 8000

# 2. 重置/准备测试数据库（可选）
# 删除 mianba.db 后重启服务会自动重建

# 3. 打开前端页面
# 浏览器访问 http://localhost:8000/login.html
```

### 3.2 测试数据准备

| 数据项 | 说明 |
|--------|------|
| 测试手机号 | `13800000001` ~ `13800000005`（验证码：`123456` / 通过短信渠道） |
| 测试商品 | `test_01`（0.1 元复盘 x1）、`test_membership`（0.1 元测试会员） |
| 测试配额 | 注册赠送复盘 x3、模拟 x1、简历评估 x1 |
| 测试简历 | 准备 3 份 PDF 简历：正常简历、空内容 PDF、大于 5MB 的 PDF |

### 3.3 执行顺序建议

```
第一轮（P0 冒烟）: 登录注册 -> 复盘 -> 模拟面试 -> 支付 -> 简历评估 -> 配额/权益
第二轮（P0 边界）: 各模块边界测试并行执行
第三轮（P1）: 签到 -> 兑换 -> 收藏 -> 订单查询
第四轮（P2）: 反馈 -> 活动 -> 用户信息
```

---

## 四、P0 核心模块测试用例

---

### 4.1 登录注册（Auth）

#### 4.1.1 功能测试

| 编号 | 用例名称 | 前置条件 | 测试步骤 | 预期结果 | 实际结果 | 状态 |
|------|----------|----------|----------|----------|----------|------|
| AUTH-FT-001 | 发送验证码-成功 | 有效手机号 | POST `/api/send_code` `{"phone": "13800000001"}` | 返回 `{"success": true, "message": "验证码已发送"}` | - | - |
| AUTH-FT-002 | 手机号+验证码登录-新用户 | 手机号未注册 | POST `/api/login_by_phone` `{"phone": "13800000001", "code": "123456"}` | 自动注册并返回 `access_token` + `user_id` | - | - |
| AUTH-FT-003 | 手机号+验证码登录-老用户 | 手机号已注册 | POST `/api/login_by_phone` `{"phone": "13800000001", "code": "123456"}` | 返回 `access_token`，不重复创建用户 | - | - |
| AUTH-FT-004 | 密码登录 | 已设置密码 | POST `/api/login` `{"phone": "13800000001", "password": "123456"}` | 返回 `access_token` | - | - |
| AUTH-FT-005 | 设置密码 | 已登录，未设置密码 | POST `/api/set_password` `{"password": "123456"}` | 返回 `{"success": true}` | - | - |
| AUTH-FT-006 | 修改昵称 | 已登录 | PUT `/api/user/nickname` `{"nickname": "测试用户"}` | 返回 `{"success": true}` | - | - |
| AUTH-FT-007 | 刷新 Token | 持有有效 Token | POST `/api/refresh_token` | 返回新的 `access_token` | - | - |
| AUTH-FT-008 | 重置密码-发送验证码 | 已登录 | POST `/api/password/reset/send_code` | 返回 `{"success": true}` | - | - |
| AUTH-FT-009 | 重置密码-确认 | 已获取验证码 | POST `/api/password/reset/confirm` `{"code": "123456", "password": "newpass"}` | 返回 `{"success": true}` | - | - |

#### 4.1.2 边界测试

| 编号 | 用例名称 | 测试步骤 | 预期结果 | 状态 |
|------|----------|----------|----------|------|
| AUTH-BT-001 | 手机号格式-少于11位 | POST `/api/send_code` `{"phone": "1380000000"}` | 400 错误："手机号格式错误" | - |
| AUTH-BT-002 | 手机号格式-多于11位 | POST `/api/send_code` `{"phone": "138000000012"}` | 400 错误："手机号格式错误" | - |
| AUTH-BT-003 | 手机号格式-含字母 | POST `/api/send_code` `{"phone": "1380000000a"}` | 400 错误："手机号格式错误" | - |
| AUTH-BT-004 | 手机号格式-空字符串 | POST `/api/send_code` `{"phone": ""}` | 400 错误："手机号格式错误" | - |
| AUTH-BT-005 | 登录-验证码错误 | POST `/api/login_by_phone` `{"phone": "13800000001", "code": "000000"}` | 400 错误："验证码错误或已过期" | - |
| AUTH-BT-006 | 登录-验证码过期 | 等待验证码过期（通常5分钟）后登录 | 400 错误："验证码错误或已过期" | - |
| AUTH-BT-007 | 登录-未传验证码 | POST `/api/login_by_phone` `{"phone": "13800000001"}` | 422 参数验证错误 | - |
| AUTH-BT-008 | 设置密码-小于6位 | POST `/api/set_password` `{"password": "12345"}` | 400 错误："密码至少6位" | - |
| AUTH-BT-009 | 设置密码-未登录 | 不传 Authorization header | 401 未授权 | - |
| AUTH-BT-010 | Token 过期 | 使用过期 Token 请求需鉴权接口 | 401 未授权 | - |
| AUTH-BT-011 | Token 格式错误 | Authorization: `Bearer invalid_token` | 401 未授权 | - |
| AUTH-BT-012 | 并发发送验证码 | 同一手机号 60s 内重复请求 | 返回限频提示或 429 | - |

#### 4.1.3 前端冒烟

| 编号 | 用例名称 | 测试步骤 | 预期结果 | 状态 |
|------|----------|----------|----------|------|
| AUTH-UI-001 | 登录页渲染 | 访问 `login.html` | 手机号输入框、验证码输入框、获取验证码按钮、登录按钮正常显示 | - |
| AUTH-UI-002 | 验证码倒计时 | 点击"获取验证码" | 按钮进入 60s 倒计时，不可重复点击 | - |
| AUTH-UI-003 | 登录成功跳转 | 输入正确手机号+验证码登录 | 跳转到 `home.html`，首页正常渲染 | - |
| AUTH-UI-004 | 未登录访问首页 | 清除 Token，直接访问 `home.html` | 自动跳转到 `login.html` | - |

---

### 4.2 智能复盘（Interview Review）

#### 4.2.1 功能测试

| 编号 | 用例名称 | 前置条件 | 测试步骤 | 预期结果 | 状态 |
|------|----------|----------|----------|----------|------|
| REV-FT-001 | 上传录音文件-成功 | 有复盘配额，文件 ≤ 最大时长 | POST `/api/upload_and_recognize` 上传 MP3 文件 | 返回 `{"success": true, "record_id": "...", "segments": [...]}` | - |
| REV-FT-002 | 文本复盘-成功 | 有复盘配额 | POST `/api/analyze_text` 提交 QA pairs | 返回 `{"success": true, "record_id": "...", "qa_pairs": [...], "summary": "..."}` | - |
| REV-FT-003 | 上传并分析-成功 | 有复盘配额 | POST `/api/analyze` 提交 dialogue_text | 返回 AI 评分和解析结果 | - |
| REV-FT-004 | 异步上传-提交任务 | 有复盘配额 | POST `/api/upload_and_analyze_async` 上传文件 | 返回 `{"success": true, "task_id": "..."}` | - |
| REV-FT-005 | 复盘历史列表 | 已有复盘记录 | GET `/api/interview/list` | 返回分页的复盘记录列表 | - |
| REV-FT-006 | 删除复盘记录 | 已有复盘记录 | DELETE `/api/interview/record/{record_id}` | 返回 `{"success": true, "message": "删除成功"}` | - |
| REV-FT-007 | 复盘反馈-有用 | 已有复盘记录 | POST `/api/feedback` `{"record_id": "...", "qa_index": 0, "useful": true}` | 返回 `{"success": true}` | - |

#### 4.2.2 边界测试

| 编号 | 用例名称 | 测试步骤 | 预期结果 | 状态 |
|------|----------|----------|----------|------|
| REV-BT-001 | 无复盘配额-上传 | 复盘配额为 0 时上传录音 | 402 错误："无可用复盘包" | - |
| REV-BT-002 | 无复盘配额-分析 | 复盘配额为 0 时调用分析 | 402 错误："无可用复盘包" | - |
| REV-BT-003 | 录音超最大时长 | 上传超过配额最大时长的录音（如 basic 超过 30 分钟） | 400 错误："录音时长超出限制（最大30分钟）" | - |
| REV-BT-004 | 文件格式不支持 | 上传 `.exe` / `.txt` 等不支持格式 | 400 错误："文件格式不支持" | - |
| REV-BT-005 | 对话文本超长 | 提交 > 25000 字的 dialogue_text | 系统自动截断前后文，正常返回分析结果 | - |
| REV-BT-006 | 项目背景超长 | 用户项目描述 > 1500 字 | 系统自动截断，正常返回分析结果 | - |
| REV-BT-007 | 重复提交分析 | 同一 record_id 重复提交 | 后一次覆盖前一次的结果，数据不报错 | - |
| REV-BT-008 | 删除不存在的记录 | DELETE 不存在的 record_id | 404 错误："记录不存在或无权删除" | - |
| REV-BT-009 | 删除他人记录 | 使用用户A的Token删除用户B的记录 | 404 错误（按 user_id 过滤，无权限） | - |
| REV-BT-010 | 空文件上传 | 上传 0 字节的音频文件 | 400 错误或 500 错误，不崩溃 | - |
| REV-BT-011 | LLM 超时 | AI 服务不可用或超时 | 500 错误："复盘分析失败" | - |

#### 4.2.3 前端冒烟

| 编号 | 用例名称 | 测试步骤 | 预期结果 | 状态 |
|------|----------|----------|----------|------|
| REV-UI-001 | 复盘页面渲染 | 访问 `interview.html` | 上传区域、历史列表、开始复盘按钮正常显示 | - |
| REV-UI-002 | 录音上传进度 | 选择音频文件上传 | 显示上传进度条，完成后自动跳转分析结果 | - |
| REV-UI-003 | 文本复盘输入 | 在文本框中输入面试对话 | 输入正常，提交按钮可点击 | - |
| REV-UI-004 | 分析结果展示 | 复盘完成，显示分析页 | 评分、QA 对、总结报告各项均正常渲染 | - |
| REV-UI-005 | 历史记录加载 | 打开复盘页面 | 历史列表从 API 加载，显示最近记录 | - |

---

### 4.3 AI 模拟面试（Mock Interview）

#### 4.3.1 功能测试

| 编号 | 用例名称 | 前置条件 | 测试步骤 | 预期结果 | 状态 |
|------|----------|----------|----------|----------|------|
| MCK-FT-001 | 创建模拟面试-基于复盘 | 已有复盘记录，有模拟配额 | POST `/api/mock/create` `{"record_id": "...", "record_type": "interview"}` | 返回 `session_id`、`total_questions`、`max_duration` | - |
| MCK-FT-002 | 开启模拟面试 | session 状态为 pending | POST `/api/mock/start/{session_id}` | 返回时间状态 `time_status`，状态变更为 in_progress | - |
| MCK-FT-003 | 获取下一题 | 面试进行中 | GET `/api/mock/next_question/{session_id}` | 返回当前题目和序号 | - |
| MCK-FT-004 | 提交回答 | 面试进行中 | POST `/api/mock/answer` `{"session_id": "...", "answer": "..."}` | 返回评分 `score`、`feedback`、`next_index` | - |
| MCK-FT-005 | 完成面试（最后一题） | 已回答完所有题 | POST `/api/mock/answer` 提交最后一题 | `finished: true`，返回 `total_score` | - |
| MCK-FT-006 | 获取面试结果 | 面试已完成 | GET `/api/mock/result/{session_id}` | 返回 session 详情、所有回答和评分、历史对比 | - |
| MCK-FT-007 | 上传面试视频 | 面试进行中或已完成 | POST `/api/mock/upload_video` `{"session_id": "...", "video": ...}` | 返回 `video_url` | - |
| MCK-FT-008 | 获取模拟报告列表 | 已有模拟报告 | GET `/api/mock/reports` | 返回报告列表 | - |
| MCK-FT-009 | 获取单份报告详情 | 报告 ID 有效 | GET `/api/mock/report/{report_id}` | 返回报告详情，含 QA 对和评分 | - |

#### 4.3.2 边界测试

| 编号 | 用例名称 | 测试步骤 | 预期结果 | 状态 |
|------|----------|----------|----------|------|
| MCK-BT-001 | 无模拟配额-创建 | 模拟配额为 0 时创建会话 | 402 错误："模拟面试次数不足" | - |
| MCK-BT-002 | 复盘记录不存在 | record_id 无效 | 404 错误："面试记录不存在" | - |
| MCK-BT-003 | 无 QA 对的复盘 | 复盘记录中没有 qa_pairs | 400 错误："该报告没有问答对" | - |
| MCK-BT-004 | 已完成会话-再次开启 | 已完成的 session | 400 错误："面试已完成" | - |
| MCK-BT-005 | 已完成的会话-提交回答 | 已完成的 session | 400 错误："面试已完成" | - |
| MCK-BT-006 | 超出时间限制 | 模拟面试超时后获取下一题 | 自动结束，返回 `finished: true, time_ended: true` | - |
| MCK-BT-007 | 音频文件数量不匹配 | 上传的音频数与问题数不一致 | 400 错误："音频文件数量与问题数量不匹配" | - |
| MCK-BT-008 | 所有问题已回答完毕 | 已全部回答完，再次提交 | 400 错误："所有问题已回答完毕" | - |
| MCK-BT-009 | 语音识别失败 | 上传无声/噪音音频 | 回答文本为 `[语音识别失败]`，流程继续不崩溃 | - |

#### 4.3.3 前端冒烟

| 编号 | 用例名称 | 测试步骤 | 预期结果 | 状态 |
|------|----------|----------|----------|------|
| MCK-UI-001 | 模拟面试页面渲染 | 访问 `mock.html` / `mock_interview.html` | 题目展示区、回答输入区、提交按钮、计时器正常 | - |
| MCK-UI-002 | 多轮对话流程 | 创建会话后开始面试 | 逐题回答，每题提交后显示评分和反馈，自动进入下一题 | - |
| MCK-UI-003 | 面试完成页面 | 完成所有题目 | 显示总得分、每题评分、优化建议、历史对比 | - |
| MCK-UI-004 | 视频录制上传 | 点击开始录制 -> 结束录制 -> 上传 | 视频成功上传，可在结果页查看 | - |

---

### 4.4 支付（Payment）

#### 4.4.1 功能测试

| 编号 | 用例名称 | 前置条件 | 测试步骤 | 预期结果 | 状态 |
|------|----------|----------|----------|----------|------|
| PAY-FT-001 | 创建订单-复盘商品 | 已登录 | POST `/api/create_order` `{"product_type": "review_times", "product_id": "single_60min", "payment_type": "alipay", "quantity": 1}` | 返回 `{"success": true, "order_id": "...", "pay_url": "..."}` | - |
| PAY-FT-002 | 创建订单-模拟商品 | 已登录 | POST `/api/create_order` `{"product_type": "mock_times", "product_id": "mock_single", "payment_type": "wxpay", "quantity": 1}` | 返回订单信息和支付二维码 | - |
| PAY-FT-003 | 创建订单-套餐 | 已登录 | POST `/api/create_order` `{"product_type": "bundle", "product_id": "bundle_1", "payment_type": "alipay", "quantity": 1}` | 返回订单信息 | - |
| PAY-FT-004 | 创建订单-会员 | 已登录 | POST `/api/create_order` `{"product_type": "membership", "product_id": "test_membership", "payment_type": "alipay", "quantity": 1}` | 返回订单信息 | - |
| PAY-FT-005 | 查看订单详情 | 订单已创建 | GET `/api/order/{order_id}` | 返回订单详情，含 `status: "pending"` | - |
| PAY-FT-006 | 查看用户订单列表 | 有历史订单 | GET `/api/orders` | 返回用户所有订单，按时间倒序 | - |
| PAY-FT-007 | 支付回调处理 | ZPay 回调模拟 | GET/POST `/api/payment/callback` 携带正确参数和签名 | 返回 `"success"`，订单状态变更为 `paid` | - |
| PAY-FT-008 | 重新发起支付 | 订单状态为 pending | POST `/api/order/{order_id}/pay` `{"payment_type": "alipay"}` | 返回新的支付二维码 | - |

#### 4.4.2 边界测试

| 编号 | 用例名称 | 测试步骤 | 预期结果 | 状态 |
|------|----------|----------|----------|------|
| PAY-BT-001 | 不存在的商品 ID | POST `/api/create_order` 传无效 product_id | 400 错误 | - |
| PAY-BT-002 | 数量为 0 | POST `/api/create_order` `{"quantity": 0}` | 422 参数验证错误 | - |
| PAY-BT-003 | 数量为负数 | POST `/api/create_order` `{"quantity": -1}` | 422 参数验证错误 | - |
| PAY-BT-004 | 支付类型无效 | POST `/api/create_order` `{"payment_type": "unionpay"}` | 400 错误或不支持的支付方式 | - |
| PAY-BT-005 | 查看他人订单 | 用户A查看用户B的 order_id | 403 错误："无权访问此订单" | - |
| PAY-BT-006 | 不存在订单 | GET `/api/order/nonexistent_id` | 404 错误："订单不存在" | - |
| PAY-BT-007 | 已支付订单-重新支付 | 订单状态为 paid | 400 错误："订单状态不是待支付" | - |
| PAY-BT-008 | 支付回调-签名错误 | 回调参数中 sign 不正确 | 回调处理失败，但返回 `"success"` 避免重试 | - |
| PAY-BT-009 | 支付回调-参数缺失 | 回调参数不完整 | 回调处理失败，返回 `"success"` | - |
| PAY-BT-010 | 支付回调重复通知 | ZPay 重复发送同一条回调 | 幂等处理，不重复发放配额 | - |

#### 4.4.3 数据一致性校验

| 编号 | 用例名称 | 测试步骤 | 预期结果 | 状态 |
|------|----------|----------|----------|------|
| PAY-DC-001 | 支付成功后配额发放 | 回调处理成功后查询用户配额 | 对应商品类型的配额增加正确数量（如 `single_60min` 赠送 1 次复盘） | - |
| PAY-DC-002 | 会员购买后权益生效 | 购买 `test_membership` 并回调成功 | `user_membership` 表有记录，`plan_id` 正确，`expire_at` 为购买后 30 天 | - |
| PAY-DC-003 | 套餐购买-多类型配额 | 购买 `bundle_1`（复盘x1+模拟x1） | 复盘和模拟配额各增加 1 次 | - |
| PAY-DC-004 | 订单金额一致性 | 确认订单 `amount` 与商品价格一致 | `single_60min` 价格为 9.9，订单金额为 9.9 | - |

#### 4.4.4 前端冒烟

| 编号 | 用例名称 | 测试步骤 | 预期结果 | 状态 |
|------|----------|----------|----------|------|
| PAY-UI-001 | 商城页面渲染 | 访问 `buy.html` | 商品列表、价格、购买按钮正常显示 | - |
| PAY-UI-002 | 选择商品并下单 | 点击商品 -> 选择支付方式 -> 提交订单 | 弹出支付二维码或跳转支付页面 | - |
| PAY-UI-003 | 订单页面渲染 | 访问 `orders.html` | 历史订单列表、订单状态标签正常展示 | - |
| PAY-UI-004 | 支付成功反馈 | 模拟支付成功后回到订单页 | 订单状态变为"已支付"，配额刷新 | - |

---

### 4.5 简历评估（Resume Evaluation）

#### 4.5.1 功能测试

| 编号 | 用例名称 | 前置条件 | 测试步骤 | 预期结果 | 状态 |
|------|----------|----------|----------|----------|------|
| RES-FT-001 | 上传并分析简历 | 有简历评估配额，有效 PDF | POST `/api/resume-analyzer/analyze` 上传 PDF + 可选 JD 文本 | 返回 `{"success": true, "data": {...}, "record_id": "..."}` | - |
| RES-FT-002 | 带 JD 分析 | 同上，带 jd_text | POST `/api/resume-analyzer/analyze` 上传 PDF + `jd_text` | 分析报告中岗位匹配度更高，建议更精准 | - |
| RES-FT-003 | 查看评估历史 | 已有评估记录 | GET `/api/resume-analyzer/history` | 返回历史记录列表，含文件名、分数、时间 | - |
| RES-FT-004 | 查看单条评估详情 | 已有评估记录 | GET `/api/resume-analyzer/history/{record_id}` | 返回完整的评估结果 JSON | - |
| RES-FT-005 | 删除评估记录 | 已有评估记录 | DELETE `/api/resume-analyzer/history/{record_id}` | 返回 `{"success": true, "message": "删除成功"}` | - |

#### 4.5.2 边界测试

| 编号 | 用例名称 | 测试步骤 | 预期结果 | 状态 |
|------|----------|----------|----------|------|
| RES-BT-001 | 无配额-分析 | 简历评估配额为 0 | 402 错误："简历评估次数不足" | - |
| RES-BT-002 | 不支持的文件格式 | 上传 `.docx` / `.png` / `.txt` 文件 | 400 错误："仅支持PDF格式简历" | - |
| RES-BT-003 | 文件超过 5MB | 上传大于 5MB 的 PDF | 400 错误："文件大小不能超过5MB" | - |
| RES-BT-004 | 空 PDF 文件 | 上传空白/无文本 PDF | 400 错误："未能从PDF中提取到文本内容" | - |
| RES-BT-005 | 无 JD 文本 | 仅上传简历，不传 JD | 正常分析，岗位类型自动检测 | - |
| RES-BT-006 | 不存在的记录详情 | GET 不存在的 record_id | 404 错误："记录不存在" | - |
| RES-BT-007 | 删除他人记录 | 用户A删除用户B的记录 | 404 错误（按 user_id 过滤） | - |
| RES-BT-008 | LLM 返回格式异常 | AI 返回非 JSON 格式 | 500 错误："分析结果解析失败" | - |

#### 4.5.3 前端冒烟

| 编号 | 用例名称 | 测试步骤 | 预期结果 | 状态 |
|------|----------|----------|----------|------|
| RES-UI-001 | 简历评估页面渲染 | 访问 `resume-analyzer.html` | 上传区域、JD 输入框、历史记录按钮正常 | - |
| RES-UI-002 | 文件上传交互 | 选择 PDF 文件 | 文件名显示、上传按钮可用 | - |
| RES-UI-003 | 评估结果展示 | 分析完成 | 总分、雷达图、维度分、优劣势、改进建议都正常渲染 | - |
| RES-UI-004 | 历史记录查看 | 点击查看历史 | 历史列表加载，可点击查看详情 | - |

---

### 4.6 配额发放（Quota Granting）

#### 4.6.1 功能测试

| 编号 | 用例名称 | 前置条件 | 测试步骤 | 预期结果 | 状态 |
|------|----------|----------|----------|----------|------|
| QTA-FT-001 | 注册赠送配额 | 新用户注册登录 | 查看用户信息 GET `/api/user/info` | 复盘 x3、模拟 x1、简历评估 x1（30天有效） | - |
| QTA-FT-002 | 购买赠送配额（premium） | 支付回调成功处理 | 查询用户 `user_quota_items` | 新增对应类型的 premium 级别配额记录 | - |
| QTA-FT-003 | 面豆兑换配额 | 面豆余额充足 | POST `/api/exchange/analysis` | 面豆扣减 50，复盘配额 +1（basic，30天） | - |
| QTA-FT-004 | 配额扣减-复盘 | 有复盘配额 | 调用复盘分析接口 | 配额数 -1，`user_quotas` 表相应字段更新 | - |
| QTA-FT-005 | 配额扣减-模拟 | 有模拟配额 | 创建模拟面试会话 | 模拟配额 -1 | - |
| QTA-FT-006 | 配额扣减-简历评估 | 有简历评估配额 | 提交简历分析 | 简历评估配额 -1 | - |
| QTA-FT-007 | 配额汇总查询 | 有多个来源的配额 | GET `/api/user/info` 或配额相关接口 | 返回各类型配额的总数和使用情况 | - |
| QTA-FT-008 | 扣减顺序-basic优先 | 同时有 basic + premium 配额 | 使用 1 次复盘 | 先扣减 basic 级别配额 | - |

#### 4.6.2 边界测试

| 编号 | 用例名称 | 测试步骤 | 预期结果 | 状态 |
|------|----------|----------|----------|------|
| QTA-BT-001 | 配额为 0-使用 | 所有类型配额均为 0 | 对应功能返回 402 额度不足错误 | - |
| QTA-BT-002 | 配额刚好用完 | 配额只剩 1 次，用完后再使用 | 第一次成功，第二次返回 402 | - |
| QTA-BT-003 | 配额过期 | 使用已过期的配额批次 | expire 清理逻辑自动标记 remaining 为 0，用户感知为配额不足 | - |
| QTA-BT-004 | 大量配额叠加 | 多次购买/兑换，同一类型多个批次 | 总额汇总正确，扣减按过期时间顺序消费 | - |
| QTA-BT-005 | premium 耗尽后切 basic | premium 用完，还有 basic | 自动切换到 basic 继续使用 | - |
| QTA-BT-006 | 所有配额类型均耗尽 | 复盘、模拟、简历评估全部为 0 | 三个功能入口均提示配额不足 | - |
| QTA-BT-007 | 并发扣减 | 同时发送多个使用请求 | 数据库事务保证扣减原子性，不超扣 | - |

---

### 4.7 权益/会员管理（Membership & Benefits）

#### 4.7.1 功能测试

| 编号 | 用例名称 | 前置条件 | 测试步骤 | 预期结果 | 状态 |
|------|----------|----------|----------|----------|------|
| MBR-FT-001 | 会员日配额-复盘 | 购买月卡，会员有效 | 一天内首次使用复盘 | `consume_membership_quota` 返回 `true`，`review_used` + 1 | - |
| MBR-FT-002 | 会员日配额-模拟 | 同上 | 一天内首次使用模拟 | 模拟日配额 + 1 | - |
| MBR-FT-003 | 会员日配额-超限 | 当天已用完日配额 | 再次使用 | 返回 `false`，回退到检查普通配额 | - |
| MBR-FT-004 | 会员日配额-次日重置 | 当天用完日配额 | 第二天再次使用 | 日配额重置，可正常使用 | - |
| MBR-FT-005 | 会员过期-失效 | 会员已过期 | 尝试使用会员权益 | `consume_membership_quota` 返回 `false` | - |
| MBR-FT-006 | Premium 权益-导出 | 购买过 premium 包 | 调用 `/api/mock/report/{id}` | `can_export: true, can_copy: true` | - |
| MBR-FT-007 | Basic 权益-无导出权限 | 仅 basic 配额 | 调用 `/api/mock/report/{id}` | `can_export: false, can_copy: false` | - |
| MBR-FT-008 | 会员权益-最大时长 | 会员用户使用复盘 | `get_user_max_review_duration` 返回会员套餐的 max_duration（如 90 分钟） | - |
| MBR-FT-009 | Premium 权益-最大时长 | premium 用户使用复盘 | 返回对应商品的 max_duration | - |
| MBR-FT-010 | Basic 权益-最大时长 | basic 用户使用复盘 | 返回 30 分钟 | - |

#### 4.7.2 边界测试

| 编号 | 用例名称 | 测试步骤 | 预期结果 | 状态 |
|------|----------|----------|----------|------|
| MBR-BT-001 | 会员到期当天 | 会员最后一天有效 | 到期前可使用，到期后不可用 | - |
| MBR-BT-002 | 终身会员-永不过期 | 购买 lifetime | `expire_at` 为 `null`，始终有效 | - |
| MBR-BT-003 | 会员+次数包叠加 | 同时有会员和 premium 次数包 | 权益取并集，最大时长取最高值 | - |
| MBR-BT-004 | 多次购买同一商品 | 购买同一 product_id 多次 | 配额叠加为多个批次，过期时间分别计算 | - |
| MBR-BT-005 | 时长权限-无配额无会员 | 配额和会员均为空 | `get_user_max_review_duration` 返回 0 | - |

---

## 五、P1 模块测试用例

---

### 5.1 签到（Sign-In）

| 编号 | 用例名称 | 测试步骤 | 预期结果 | 状态 |
|------|----------|----------|----------|------|
| SGN-FT-001 | 首次签到 | POST `/api/sign/in` | 成功签到，获得随机 1-30 面豆 | - |
| SGN-FT-002 | 今日已签到-重复签到 | 当日已签到后再次请求 | 400 错误："今日已签到" | - |
| SGN-FT-003 | 查询签到状态-已签到 | 今日已签到 | GET `/api/sign/status` | `signed_in: true`，含连续天数 | - |
| SGN-FT-004 | 查询签到状态-未签到 | 今日未签到 | GET `/api/sign/status` | `signed_in: false` | - |
| SGN-FT-005 | 连续签到统计 | 连续签到多天 | 连续天数递增，中断后重置为 1 | - |
| SGN-FT-006 | 面豆余额更新 | 签到成功后 | 用户 `cocoa_beans` 增加对应的随机数量 | - |

---

### 5.2 面豆兑换（Exchange）

| 编号 | 用例名称 | 测试步骤 | 预期结果 | 状态 |
|------|----------|----------|----------|------|
| EXC-FT-001 | 兑换复盘 | POST `/api/exchange/analysis`（面豆 ≥ 50） | 成功，面豆 -50，复盘配额 +1 | - |
| EXC-FT-002 | 兑换模拟面试 | POST `/api/exchange/mock`（面豆 ≥ 100） | 成功，面豆 -100，模拟配额 +1 | - |
| EXC-FT-003 | 兑换简历评估 | POST `/api/exchange/resume_eval`（面豆 ≥ 20） | 成功，面豆 -20，简历评估配额 +1 | - |
| EXC-FT-004 | 面豆不足-兑换复盘 | 面豆 < 50 | 400 错误：面豆不足提示 | - |
| EXC-FT-005 | 面豆不足-兑换模拟 | 面豆 < 100 | 400 错误 | - |
| EXC-FT-006 | 面豆不足-兑换简历评估 | 面豆 < 20 | 400 错误 | - |
| EXC-FT-007 | 面豆刚好够-兑换 | 面豆 = 50 兑换复盘 | 成功，面豆变为 0 | - |
| EXC-FT-008 | 面豆记录查询 | 多次兑换后 | `cocoa_bean_records` 表中有对应的收入和支出记录 | - |

---

### 5.3 收藏（Favorite）

| 编号 | 用例名称 | 测试步骤 | 预期结果 | 状态 |
|------|----------|----------|----------|------|
| FAV-FT-001 | 收藏-未收藏状态 | POST `/api/favorite/toggle` `{"target_type": "quiz", "target_id": "1"}` | 收藏成功，返回 `favorited: true` | - |
| FAV-FT-002 | 取消收藏-已收藏 | 再次 toggle 同一内容 | 取消成功，返回 `favorited: false` | - |
| FAV-FT-003 | 收藏列表 | GET `/api/favorite/list` | 返回已收藏的内容列表 | - |
| FAV-FT-004 | 收藏不存在的内容 | toggle 不存在的 target_id | 收藏记录仍可创建（宽松校验），或返回错误 | - |

---

### 5.4 订单查询（Order Query）

| 编号 | 用例名称 | 测试步骤 | 预期结果 | 状态 |
|------|----------|----------|----------|------|
| ORD-FT-001 | 订单列表-有订单 | 用户有历史订单 | GET `/api/orders` | 返回订单列表，含所有字段 | - |
| ORD-FT-002 | 订单列表-无订单 | 新用户无订单 | GET `/api/orders` | 返回空列表 `{"success": true, "orders": []}` | - |
| ORD-FT-003 | 订单详情-各种状态 | 查询不同状态的订单 | 字段 `status` 正确：pending / paid / expired | - |
| ORD-FT-004 | 订单按时间排序 | 多个订单 | 订单列表按 created_at 倒序排列 | - |

---

## 六、P2 模块测试用例

---

### 6.1 意见反馈（Feedback）

| 编号 | 用例名称 | 测试步骤 | 预期结果 | 状态 |
|------|----------|----------|----------|------|
| FDB-FT-001 | 提交反馈-登录用户 | POST `/api/user/feedback` `{"type": "suggestion", "content": "建议..."}` | 返回 `{"success": true}` | - |
| FDB-FT-002 | 提交反馈-公开反馈 | POST `/api/feedback/public` `{"name": "用户", "content": "好评"}` | 返回 `{"success": true}` | - |
| FDB-FT-003 | 查看我的反馈 | 已有反馈记录 | GET `/api/user/feedback` | 返回我的所有反馈列表 | - |
| FDB-FT-004 | 查看公开反馈 | GET `/api/feedback/public` | 返回公开反馈（前50条） | - |
| FDB-FT-005 | 反馈内容为空 | POST 空 content | 422 或 400 错误 | - |

---

### 6.2 活动/福利（Events）

| 编号 | 用例名称 | 测试步骤 | 预期结果 | 状态 |
|------|----------|----------|----------|------|
| EVT-FT-001 | 活动列表 | GET `/api/events/list` | 返回当前可用活动列表 | - |
| EVT-FT-002 | 领取福利-活动存在 | POST `/api/events/claim` | 领取成功，配额或面豆发放 | - |
| EVT-FT-003 | 重复领取 | 领取后再次 claim | 400 错误：已领取 | - |
| EVT-FT-004 | 领取记录 | GET `/api/events/records` | 返回领取历史 | - |

---

### 6.3 用户信息（User Info）

| 编号 | 用例名称 | 测试步骤 | 预期结果 | 状态 |
|------|----------|----------|----------|------|
| USR-FT-001 | 获取用户信息 | GET `/api/user/info` | 返回用户信息包含 phone、nickname、avatar、cocoa_beans、quota 等 | - |
| USR-FT-002 | 修改昵称-正常 | PUT `/api/user/nickname` `{"nickname": "新昵称"}` | 更新成功 | - |
| USR-FT-003 | 修改昵称-空字符串 | `{"nickname": ""}` | 400 错误 | - |
| USR-FT-004 | 修改昵称-超长 | `{"nickname": "A...（>50字）"}` | 400 或自动截断 | - |

---

## 七、全局测试项

### 7.1 鉴权安全测试

| 编号 | 用例名称 | 测试步骤 | 预期结果 | 状态 |
|------|----------|----------|----------|------|
| SEC-FT-001 | 未登录访问需鉴权接口 | 所有 POST/PUT/DELETE 接口不传 Token | 401 未授权 | - |
| SEC-FT-002 | Token 伪造 | 使用任意伪造的 JWT | JWT 解码失败，401 | - |
| SEC-FT-003 | 越权访问他人数据 | 用用户A的 Token 操作用户B的数据 | 403 或被 user_id 过滤返回空/404 | - |
| SEC-FT-004 | SQL 注入 | 参数中传 SQL 注入 payload（如 `' OR 1=1 --`） | 参数化为空或无效值，不泄露数据 | - |
| SEC-FT-005 | XSS | 昵称/反馈内容中包含 `<script>alert(1)</script>` | 存储时不过滤，但渲染时 HTML 转义 | - |

### 7.2 后端稳定性测试

| 编号 | 用例名称 | 测试步骤 | 预期结果 | 状态 |
|------|----------|----------|----------|------|
| STB-FT-001 | 服务启动 | `uvicorn main:app --reload` | 无报错，端口监听正常 | - |
| STB-FT-002 | 数据库迁移 | 删除 mianba.db 重启 | 自动建表，数据初始化（商品/会员套餐） | - |
| STB-FT-003 | 连续多次请求 | 高频调用同一 API（如 50 次/秒） | 服务不崩溃，返回正常响应或 429 | - |
| STB-FT-004 | 大文件上传 | 上传 50MB 文件 | 服务不 OOM，返回文件大小超限错误 | - |
| STB-FT-005 | LLM 超时兜底 | 暂停 LLM 服务后调用分析 | 返回 500 错误，不挂起 | - |

### 7.3 前端兼容性测试

| 编号 | 用例名称 | 测试步骤 | 预期结果 | 状态 |
|------|----------|----------|----------|------|
| CMP-UI-001 | Chrome 浏览器 | 所有页面在 Chrome 最新版打开 | 正常渲染，功能正常 | - |
| CMP-UI-002 | Firefox 浏览器 | 所有页面在 Firefox 最新版打开 | 正常渲染，功能正常 | - |
| CMP-UI-003 | Edge 浏览器 | 所有页面在 Edge 最新版打开 | 正常渲染，功能正常 | - |
| CMP-UI-004 | 移动端视口 | Chrome DevTools 模拟 iPhone/Android 屏幕 | 页面布局自适应，不溢出 | - |

---

## 八、测试数据构造指南

### 8.1 快速构造测试数据

```python
# 1. 快速注册测试用户（通过 API）
POST /api/login_by_phone
{
    "phone": "13800000001",
    "code": "123456"  # 需确保验证码有效
}

# 2. 手动插入测试配额（直接操作数据库）
INSERT INTO user_quota_items (uuid, user_id, quota_type, source, remaining, expires_at, level, created_at)
VALUES 
('uuid-1', 'test-user-id', 'review', 'register', 3, datetime('now', '+30 days'), 'basic', datetime('now')),
('uuid-2', 'test-user-id', 'mock', 'register', 1, datetime('now', '+30 days'), 'basic', datetime('now')),
('uuid-3', 'test-user-id', 'resume_eval', 'register', 1, datetime('now', '+30 days'), 'basic', datetime('now'));

# 3. 手动插入面豆余额
UPDATE users SET cocoa_beans = 200 WHERE user_id = 'test-user-id';

# 4. 插入测试复盘记录（含 QA 对）
INSERT INTO interview_records (record_id, user_id, audio_filename, full_text, created_at)
VALUES ('test-record-001', 'test-user-id', '测试面试.mp3', '面试对话内容...', datetime('now'));
```

### 8.2 测试商品清单（本地可用）

| 商品 ID | 名称 | 价格 | 用途 |
|---------|------|------|------|
| `test_01` | 测试商品 | 0.1 元 | 快速测试支付流程 |
| `test_membership` | 测试会员 | 0.1 元 | 快速测试会员权益 |
| `single_60min` | 高级复盘 | 9.9 元 | 复盘购买流程测试 |
| `mock_single` | 模拟体验 | 12.9 元 | 模拟面试购买测试 |
| `bundle_1` | 初试锋芒 | 19.9 元 | 套餐购买测试 |
| `monthly` | 面侠·月卡 | 79.9 元 | 会员购买测试 |

---

## 九、发布 Checklist

### 9.1 MVP 发布准入标准

| 检查项 | 标准 | 通过条件 |
|--------|------|----------|
| **P0 用例通过率** | ≥ 95% | 所有 P0 功能测试用例通过 |
| **P0 阻塞缺陷** | 0 个 | 无 P0-S0 级别未关闭缺陷 |
| **P0 严重缺陷** | ≤ 2 个 | 无 P0-S1 级别未关闭缺陷，或有但已确认规避方案 |
| **支付流程** | 完整走通 | 从下单 -> 回调 -> 配额发放全链路验证通过 |
| **核心接口** | 不报错 | 复盘/模拟/简历评估/登录/支付 5 个核心模块 API 正常返回 |
| **服务启动** | 正常 | 后端 `uvicorn main:app` 启动无报错 |
| **数据迁移** | 自动 | 从零启动时数据库自动建表、商品初始化 |

### 9.2 上线前检查

- [ ] 所有 P0 测试用例执行完毕，结果记录在 `local_test.md` 中
- [ ] 支付回调在本地模拟通过（可使用 curl 模拟 ZPay 回调）
- [ ] 数据库迁移脚本经过验证（从空库启动正常）
- [ ] 配置文件中的密钥/Token 已检查，无硬编码泄露
- [ ] 前端页面无 404 资源加载错误
- [ ] 后端日志级别调整为生产环境配置
- [ ] CORS 配置已确认（如有跨域需求）
- [ ] 各页面间导航链接正确（不跳 404）

---

## 十、风险与应对

| 风险项 | 影响 | 概率 | 应对措施 |
|--------|------|------|----------|
| 阿里云 SMS 服务不可用 | 用户无法登录注册 | 低 | 本地测试用固定验证码 `123456` 绕过 |
| ZPay 支付服务不可用 | 无法下单支付 | 中 | 本地 Mock 回调接口，验证订单状态流转 |
| LLM API 超时/限流 | 复盘/模拟/简历评估不可用 | 中 | 前端加 loading 态和超时提示，后端设置超时兜底 |
| SQLite 并发写入冲突 | 高并发下数据不一致 | 低 | MVP 阶段可接受，后续迁移 MySQL |
| 语音识别 ASR 失败 | 复盘录音无法转文字 | 中 | 提供文本复盘替代方案 |
| 文件上传 OSS 失败 | 录音/视频/简历无法存储 | 中 | 本地 Temp 目录兜底，返回错误提示 |

---

## 十一、测试执行记录

| 测试轮次 | 日期 | 测试人 | 执行模块 | 通过/总数 | 阻塞缺陷 | 严重缺陷 | 备注 |
|----------|------|--------|----------|-----------|----------|----------|------|
| 第1轮-P0冒烟 | - | - | 登录注册、复盘、模拟面试 | -/ - | - | - | - |
| 第2轮-P0边界 | - | - | 边界测试 | -/ - | - | - | - |
| 第3轮-P1功能 | - | - | 签到、兑换、收藏 | -/ - | - | - | - |
| 第4轮-P2回归 | - | - | 反馈、活动、用户信息 | -/ - | - | - | - |
| 第5轮-全局回归 | - | - | 鉴权、稳定性、兼容性 | -/ - | - | - | - |

---

## 十二、附录

### 12.1 常用 curl 测试命令

```bash
# 1. 发送验证码
curl -X POST http://localhost:8000/api/send_code ^
  -H "Content-Type: application/json" ^
  -d "{\"phone\": \"13800000001\"}"

# 2. 登录（手机号+验证码）
curl -X POST http://localhost:8000/api/login_by_phone ^
  -H "Content-Type: application/json" ^
  -d "{\"phone\": \"13800000001\", \"code\": \"123456\"}"

# 3. 获取用户信息（替换 TOKEN）
curl http://localhost:8000/api/user/info ^
  -H "Authorization: Bearer YOUR_TOKEN"

# 4. 创建订单
curl -X POST http://localhost:8000/api/create_order ^
  -H "Content-Type: application/json" ^
  -H "Authorization: Bearer YOUR_TOKEN" ^
  -d "{\"product_type\": \"review_times\", \"product_id\": \"test_01\", \"payment_type\": \"alipay\", \"quantity\": 1}"

# 5. 模拟支付回调
curl -X GET "http://localhost:8000/api/payment/callback?pid=1647009&out_trade_no=ORDER_ID&trade_no=TEST123&money=0.10&sign=SIGN&sign_type=MD5"

# 6. 签到
curl -X POST http://localhost:8000/api/sign/in ^
  -H "Authorization: Bearer YOUR_TOKEN"

# 7. 面豆兑换复盘
curl -X POST http://localhost:8000/api/exchange/analysis ^
  -H "Authorization: Bearer YOUR_TOKEN"

# 8. 复盘历史列表
curl http://localhost:8000/api/interview/list ^
  -H "Authorization: Bearer YOUR_TOKEN"

# 9. 模拟面试报告列表
curl http://localhost:8000/api/mock/reports ^
  -H "Authorization: Bearer YOUR_TOKEN"
```

### 12.2 数据库快速查询

```sql
-- 查看所有用户
SELECT user_id, phone, nickname, cocoa_beans FROM users;

-- 查看用户配额汇总
SELECT user_id, review_quota, mock_quota, review_premium, review_basic FROM user_quotas;

-- 查看用户配额批次明细
SELECT * FROM user_quota_items WHERE user_id = 'user-id' AND remaining > 0 ORDER BY created_at;

-- 查看用户订单
SELECT * FROM orders WHERE user_id = 'user-id' ORDER BY created_at DESC;

-- 查看用户签到记录
SELECT * FROM sign_ins WHERE user_id = 'user-id' ORDER BY sign_date DESC;

-- 查看面豆变动记录
SELECT * FROM cocoa_bean_records WHERE user_id = 'user-id' ORDER BY created_at DESC;

-- 清理测试数据
-- DELETE FROM user_quota_items WHERE user_id = 'test-user-id';
-- DELETE FROM interview_records WHERE user_id = 'test-user-id';
-- UPDATE users SET cocoa_beans = 0 WHERE user_id = 'test-user-id';
```

---

## 十三、核心模块边界场景补充测试（全场景覆盖）

> 本部分补充主文档中未覆盖的边界场景，重点针对**并发竞态、数据一致性、状态机异常流转、极端输入、时间边界**等高风险场景。

---

### 13.1 配额扣减排序与时长过滤（全路径覆盖）

| 编号 | 用例名称 | 前置数据 | 测试步骤 | 预期结果 | 状态 |
|------|----------|----------|----------|----------|------|
| QTA-BT-008 | 同级别多记录-先短时长再过期 | basic(30min/exp3天) + basic(45min/exp1天) + basic(30min/exp1天) | 扣减 1 次 | 先扣 30min/exp1天（最短时长+最早过期） | - |
| QTA-BT-009 | 同级别多记录-同时长按过期 | basic(30min/exp3天) + basic(30min/exp1天) + basic(30min/exp7天) | 扣减 1 次 | 先扣 30min/exp1天（最早过期） | - |
| QTA-BT-010 | 时长过滤-刚好等于 | basic(30min) + premium(60min)，duration_min=30 | 扣减 | basic 刚好可用，扣 basic | - |
| QTA-BT-011 | 时长过滤-等于边界-1 | basic(30min)，duration_min=31 | 扣减 | basic max_duration=30 < 31，跳过，无 premium 则失败 | - |
| QTA-BT-012 | 时长过滤-premium也无匹配 | basic(30min) + premium(45min)，duration_min=60 | 扣减 | 两条均跳过，返回 False | - |
| QTA-BT-013 | 跨级别混合扣减-多级消耗 | basic(30min x1) + premium(60min x2)，duration_min=45 | 扣减 1 次 | basic 被跳过，扣 1 次 premium（45 不跳过 60） | - |
| QTA-BT-014 | 跨级别混合扣减-完全消耗 | basic(30min x2) + premium(60min x2) | 连续扣减 5 次 | 第1-2次扣basic，第3-4次扣premium，第5次失败 | - |
| QTA-BT-015 | mock premium_first 验证 | basic(45min) + premium(不限时) | 扣减 1 次 | 扣 premium，basic 不动 | - |
| QTA-BT-016 | mock 会员+premium+basis 完整链 | 会员(日额度1) + premium(1次) + basic(1次) | 扣减 3 次 | 第1次扣会员，第2次扣premium，第3次扣basic，第4次失败 | - |
| QTA-BT-017 | review 完整链 | basic(30min x1) + premium(60min x1) + 会员(日额度1) | 扣减 3 次 | 第1次扣basic，第2次扣premium，第3次扣会员，第4次失败 | - |

---

### 13.2 并发竞态测试（多线程时间窗口碰撞）

| 编号 | 用例名称 | 前置数据 | 测试步骤 | 预期结果 | 状态 |
|------|----------|----------|----------|----------|------|
| CON-BT-001 | 配额扣减-10线程抢3次 | basic(30min x3) | 10 个线程同时调用 `check_and_deduct_review_with_level` | 只有 3 个成功，7 个失败，剩余 0 | - |
| CON-BT-002 | 配额扣减-20线程抢1次 | premium(60min x1) | 20 个线程同时调用 | 只有 1 个成功，19 个失败 | - |
| CON-BT-003 | 会员日额度-5线程抢1次 | 会员(日额度1) | 5个线程同时调用 `consume_membership_quota` | 只有 1 个成功，4 个失败，`review_used=1` | - |
| CON-BT-004 | 兑换并发-3线程抢60面豆 | 面豆=60 | 3个线程同时 `exchange_analysis`（需50） | 1个成功面豆=10，2个失败，面豆不为负 | - |
| CON-BT-005 | 兑换+扣减并发交织 | 面豆=50，无配额 | 线程A兑换+线程B同时扣减 | 各走各的锁，互不影响 | - |
| CON-BT-006 | 创建订单并发-重复提交 | 无 | 5个线程同时创建同一商品订单 | 5 个订单都成功，order_id 不同，互不冲突 | - |
| CON-BT-007 | 多次退款并发 | premium x1 已扣 | 3个线程同时调用 `refund_quota` | 仅第1个成功恢复 remaining=1，其余返回 False | - |
| CON-BT-008 | 扣减+退款同时进行 | basic x2 | 线程A扣1次，线程B同时退1次 | 最终 remaining = 2（扣1退1=净0，但注意读-改-写被锁保护） | - |

---

### 13.3 数据一致性与状态机异常流转

#### 13.3.1 支付回调数据一致性

| 编号 | 用例名称 | 前置条件 | 测试步骤 | 预期结果 | 状态 |
|------|----------|----------|----------|----------|------|
| PAY-DC-005 | 回调-签名正确但金额不符 | 订单金额 9.9，回调传 money=9.90（相同） | `process_payment_callback` | 处理成功 | - |
| PAY-DC-006 | 回调-金额被篡改 | 订单金额 9.9，回调传 money=0.01 | 处理 | 目前无金额校验 → 仍会成功（可改进点） | - |
| PAY-DC-007 | 回调-重复 trade_no | 同一 trade_no 回调两次但 order 不同 | 处理 | 各自独立，不冲突 | - |
| PAY-DC-008 | 回调-先发配额再更新状态 | 支付成功 | 检查 `update_order_status` 和 `grant_user_benefits` 调用顺序 | 先 `grant_user_benefits` 再 `update_order_status` | - |
| PAY-DC-009 | 回调-配额发放中途宕机 | `grant_user_benefits` 执行一半抛异常 | 模拟异常 | 订单仍为 pending，ZPay 重试后可重新发放 | - |
| PAY-DC-010 | 回调-已 paid 订单重复回调 | 订单状态=paid | 再次发送相同回调 | 幂等返回 True，配额不翻倍 | - |

#### 13.3.2 兑换面豆一致性

| 编号 | 用例名称 | 前置条件 | 测试步骤 | 预期结果 | 状态 |
|------|----------|----------|----------|----------|------|
| EXC-DC-001 | 兑换-面豆扣减但配额发放失败 | 面豆=50 | 模拟 `grant_basic_review_quota` 抛异常 | 面豆已扣但配额没发 → 数据不一致（需事务保护） | - |
| EXC-DC-002 | 兑换-刚好够反复兑换 | 面豆=50 | 连续 10 次 `exchange_analysis` | 仅第1次成功，其余9次失败 | - |
| EXC-DC-003 | 兑换后面豆记录可查 | 面豆=200 | 依次兑换复盘→模拟→简历评估 | 面豆变更记录 `cocoa_bean_records` 有对应收支流水 | - |

#### 13.3.3 模拟面试状态机异常流转

| 编号 | 用例名称 | 前置条件 | 测试步骤 | 预期结果 | 状态 |
|------|----------|----------|----------|----------|------|
| MCK-SM-001 | 未创建的 session | session_id 随机 | 调任意 session 接口 | 404 错误："会话不存在" | - |
| MCK-SM-002 | 已完成 session 再 start | status=completed | POST `/api/mock/start/{session_id}` | 400 错误："面试已完成" | - |
| MCK-SM-003 | 已完成 session 再 answer | status=completed | POST `/api/mock/answer` | 400 错误："面试已完成" | - |
| MCK-SM-004 | 已完成 session 再 next_question | status=completed | GET `/api/mock/next_question/{session_id}` | 400 错误："面试已完成" | - |
| MCK-SM-005 | 全部答完后再 answer | current_index >= len(questions) | POST `/api/mock/answer` | 400 错误："所有问题已回答完毕" | - |
| MCK-SM-006 | 未 start 直接 answer | status=pending | POST `/api/mock/answer` | 允许 answer（当前代码不校验 status=pending） | - |
| MCK-SM-007 | 答题跳过-序号跳跃 | 直接答第 3 题 | POST `/api/mock/answer` 答第3题 | save_response 按 current_index 走，不检查跳跃 | - |
| MCK-SM-008 | 超时-在下次请求时触发 | 超时时间已过 | GET `/api/mock/next_question` | 自动结束，返回 `finished: true, time_ended: true` | - |
| MCK-SM-009 | 超时-同时发 answer 和 next | 超时时间已过 | 同时调 answer 和 next_question | 谁会先结束？以先检查 `check_session_time_expired` 的为准 | - |
| MCK-SM-010 | 分数超出最大范围 | 每题满分10分，10题 | 手动插入 total_score=150（max=100） | 显示异常分，但系统不崩溃 | - |

---

### 13.4 会员权益时间边界

| 编号 | 用例名称 | 前置条件 | 测试步骤 | 预期结果 | 状态 |
|------|----------|----------|----------|----------|------|
| MBR-BT-006 | 会员到期当天-可使用 | expire_at = 当天 23:59:59 | 调用 `consume_membership_quota` | 成功返回 True | - |
| MBR-BT-007 | 会员到期下一秒-不可用 | expire_at = 昨天 23:59:59 | 调用 `consume_membership_quota` | 返回 False（`expire_at < datetime.now()`） | - |
| MBR-BT-008 | 跨天重置-23:59 用掉 | 日额度=1，23:59:50 用完 | 00:00:10 再次使用 | 日额度重置，可正常使用 | - |
| MBR-BT-009 | 跨天重置-程序不重启 | 服务连续运行跨天 | 跨天前后各使用一次 | 第二次 `last_date != today` 触发重置 | - |
| MBR-BT-010 | 终身会员-expire_at 处理 | plan_id=lifetime，expire_at=null | 调用 `consume_membership_quota` | `m.get("expire_at")` 为空 → 不走过期判断 → 返回 True | - |
| MBR-BT-011 | 模拟面试 max_duration-会员+次数包 | 会员(90min) + basic(45min) | `get_user_max_mock_duration` | 优先返回会员的 90min | - |
| MBR-BT-012 | 模拟面试 max_duration-premium+basic | premium(不限时) + basic(45min) | `get_user_max_mock_duration` | premium 优先，返回 0（不限时） | - |
| MBR-BT-013 | 复盘 max_duration-无会员无配额 | 无会员，无次数包 | `get_user_max_review_duration` | 返回 0 | - |

---

### 13.5 输入极端值与异常场景

#### 13.5.1 复盘模块输入边界

| 编号 | 用例名称 | 测试数据 | 预期结果 | 状态 |
|------|----------|----------|----------|------|
| REV-BT-012 | 对话文本-极长 100K 字 | 100000 字的 dialogue_text | 截断至 ~10000 字（5000+...+5000），正常分析 | - |
| REV-BT-013 | 对话文本-纯标点符号 | `，。！？、；：“”‘’——……·` 重复 5000 字 | ASR 文本清洗后可能为空，分析返回兜底结果 | - |
| REV-BT-014 | 对话文本-全英文 | 5000 字纯英文面试对话 | 正常分析（LLM 支持中英文） | - |
| REV-BT-015 | 对话文本-特殊 Unicode | Emoji、日文、韩文、颜文字混合 | 正常处理不报错 | - |
| REV-BT-016 | QA pairs-空列表 | `{"qa_pairs": []}` | 400 错误或返回空分析结果 | - |
| REV-BT-017 | QA pairs-缺少必要字段 | `[{"question": "你好"}]`（无 answer） | `format_qa_pairs_to_dialogue` 处理 `""` 不报错 | - |
| REV-BT-018 | 音频文件-0 字节 | 空文件上传 | 400 错误或 ASR 失败兜底 | - |
| REV-BT-019 | 音频文件-超大 200MB | 200MB 文件上传 | 服务不 OOM，返回文件过大错误 | - |
| REV-BT-020 | 音频文件-格式伪装 | 将 `.exe` 重命名为 `.mp3` 上传 | 先过格式校验 → ASR 失败 → 返回错误 | - |
| REV-BT-021 | 并发上传-同一音频文件 | 两个请求同时上传同一个文件 | 分别保存为独立文件，互不影响 | - |

#### 13.5.2 模拟面试输入边界

| 编号 | 用例名称 | 测试数据 | 预期结果 | 状态 |
|------|----------|----------|----------|------|
| MCK-BT-010 | answer-极长 100K 字 | 提交 100000 字的回答 | LLM 评估可能截断，但 API 不报错 | - |
| MCK-BT-011 | answer-空字符串 | answer="" | 正常保存，LLM 评分可能较低 | - |
| MCK-BT-012 | answer-只含空格 | answer="   " | 视为空回答处理 | - |
| MCK-BT-013 | audio_files-数量为 0 | 空列表 | 400 错误："音频文件数量与问题数量不匹配" | - |
| MCK-BT-014 | audio_files-某个识别失败 | 其中一个音频为噪音 | 该题为 `[语音识别失败]`，整体流程继续 | - |
| MCK-BT-015 | video-上传超大文件 | 500MB 视频 | 服务不 OOM，OSS 上传失败或返回超限错误 | - |
| MCK-BT-016 | video-不支持格式 | `.avi` 格式 | 代码只允许 `.webm` / `.mp4`，其他统一转为 `.webm` | - |

#### 13.5.3 支付模块输入边界

| 编号 | 用例名称 | 测试数据 | 预期结果 | 状态 |
|------|----------|----------|----------|------|
| PAY-BT-011 | 创建订单-quantity=0 | quantity=0 | 422 参数验证错误 | - |
| PAY-BT-012 | 创建订单-quantity=999 | quantity=999 | 金额=price*999，正常创建，但支付时可能超限 | - |
| PAY-BT-013 | 创建订单-payment_type 非法 | payment_type="unionpay" | 目前代码不校验 payment_type 值，直接传给 ZPay | - |
| PAY-BT-014 | 创建订单-product_id=空字符串 | product_id="" | `get_product("")` 返回 None → 400 错误 | - |
| PAY-BT-015 | 支付回调-乱码参数 | GBK 编码的参数值 | 解码失败，返回 `"success"` 避免重试 | - |
| PAY-BT-016 | 支付回调-HTTP GET 超大 query | 附加 50 个无关参数 | 签名时只取 key!=sign/sign_type 的参数，不影响 | - |
| PAY-BT-017 | 重新支付-订单已过期 | status=expired | 400 错误 | - |
| PAY-BT-018 | 重新支付-订单不存在 | 随机 order_id | 404 错误 | - |
| PAY-BT-019 | 下单-不传 Authorization | 无 Token | 401 未授权 | - |

---

### 13.6 并发综合压力测试（手动/压测工具）

| 编号 | 用例名称 | 场景 | 预期指标 | 状态 |
|------|----------|------|----------|------|
| STR-001 | upload_and_recognize 高并发 | 20 用户同时上传并识别 | 全部返回结果，无 500 错误，配额扣减正确 | - |
| STR-002 | analyze 高并发 | 10 用户同时调 analyze | LLM 可能限流，但服务不崩溃 | - |
| STR-003 | mock/create + answer 串行 | 5 用户各自创建→答题→完成 | 全部正常完成，互不干扰 | - |
| STR-004 | 数据库连接池耗尽 | 50 并发请求 | 连接数超过 max_connections 时返回 503 | - |
| STR-005 | 长时间运行 | 服务连续运行 72 小时 | 无内存泄漏，无连接泄漏 | - |

---

### 13.7 自动化脚本与手动测试对照

| 模块 | 自动化测试脚本 | 覆盖断言数 | 手动需补充的场景 |
|------|--------------|-----------|-----------------|
| **配额扣减排序** | `backend/test_quota.py` | ~25 | 时长过滤边界、同级别多记录排序 |
| **配额+支付+模拟面试** | `backend/test_all.py` | ~50 | 支付回调金额校验、状态机异常流转 |
| **用户+背景+记录+收藏+反馈+历史+商品+工具** | `backend/test_modules.py` | ~70 | 超大输入、特殊字符、并发极端 |
| **并发竞态-兑换** | `test_all.py` 第8节 | 3 | 多次退款并发、扣减+退款交织 |
| **并发竞态-扣减** | `test_quota.py` 第7节 / `test_all.py` 第8节 | 2 | 20线程抢1次（更极限） |

#### 运行所有自动化脚本
```bash
cd e:\trae_project\mianba\backend
echo "=== 配额基础测试 ===" && python test_quota.py && echo "=== 全模块测试 ===" && python test_all.py && echo "=== 模块二弹测试 ===" && python test_modules.py
```

---

### 13.8 历史已知 Bug 回归清单

> 每次发版前必须回归验证以下已修复的 Bug，防止重新引入。

| 编号 | Bug 简述 | 关联模块 | 验证步骤 | 状态 |
|------|----------|----------|----------|------|
| REG-001 | `deduct_quota_with_level` 未加锁导致并发超卖 | 配额 | 开 10 线程同用户扣 3 次配额，验证不超卖 | - |
| REG-002 | `refund_quota` 硬编码 `quota_type="review"` 导致 mock 退款无效 | 配额 | mock 扣减后 refund_quota(quota_type="mock") 验证退款 | - |
| REG-003 | `get_user_max_mock_duration` 先查 basic 后查 premium 导致 premium 用户被限时 | 权益 | 有 premium 时返回 0，有 basic 时返回 45 | - |
| REG-004 | 先 `update_order_status("paid")` 再 `grant_user_benefits` 导致发放失败无法重试 | 支付 | 验证回调函数中 grant 在 update_status 之前 | - |
| REG-005 | 兑换系统 读→判断→写 非原子操作导致面豆超卖 | 兑换 | 原子 UPDATE SET ... WHERE cocoa_beans >= cost | - |
| REG-006 | `analyze` 超时兜底任务在 `upload_and_recognize` 的 try 块外部导致永不执行 | 复盘 | 确认 asyncio.create_task 在 try 块内 return 之前 | - |
| REG-007 | LLM 重试 3 次全失败后 status 未改为 "failed" 导致超时兜底二次退款 | 复盘 | 失败时 `update_interview_result(..., "failed")` | - |
