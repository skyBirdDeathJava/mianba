# 音频转文本工具技术方案

## 1. 技术栈选择

### 1.1 前端
- **框架**：React
- **语言**：TypeScript
- **状态管理**：React Context API
- **UI组件库**：Ant Design
- **HTTP客户端**：Axios
- **构建工具**：Vite

### 1.2 后端
- **语言**：Python
- **框架**：FastAPI
- **文件存储**：本地临时存储 + 火山引擎对象存储服务(TOS)
- **API调用**：requests
- **环境变量管理**：python-dotenv
- **TOS SDK**：volcengine-sdk-python

### 1.3 第三方服务
- **火山引擎录音文件识别API**：大模型录音文件识别标准版API，支持说话人区分功能

## 2. 架构设计

### 2.1 系统架构

```mermaid
graph TD
  A[前端应用] --> B[后端服务器]
  B --> C[火山引擎API]
  C --> B
  B --> A
```

### 2.2 核心流程

1. **文件上传流程**：
   - 前端接收用户上传的音频文件
   - 前端将文件通过HTTP POST请求发送到后端
   - 后端接收文件并保存到临时目录
   - 后端返回文件存储路径给前端

2. **音频识别流程**：
   - 后端读取临时存储的音频文件
   - 后端调用火山引擎录音文件识别API
   - 后端轮询识别结果
   - 识别完成后，后端将结果返回给前端

3. **结果处理流程**：
   - 前端接收识别结果
   - 前端展示识别文本
   - 前端提供复制功能

## 3. 目录结构

```
├── frontend/            # 前端应用
│   ├── src/             # 源代码
│   │   ├── components/  # 组件
│   │   ├── hooks/       # 自定义hooks
│   │   ├── services/    # API服务
│   │   ├── types/       # 类型定义
│   │   ├── App.tsx      # 应用入口
│   │   └── main.tsx     # 主入口
│   ├── public/          # 静态资源
│   ├── package.json     # 依赖管理
│   ├── tsconfig.json    # TypeScript配置
│   └── vite.config.ts   # Vite配置
├── backend/             # 后端应用
│   ├── src/             # 源代码
│   │   ├── controllers/ # 控制器
│   │   ├── services/    # 服务
│   │   ├── routes/      # 路由
│   │   ├── utils/       # 工具函数
│   │   └── app.ts       # 应用入口
│   ├── temp/            # 临时文件存储
│   ├── package.json     # 依赖管理
│   ├── tsconfig.json    # TypeScript配置
│   └── .env.example     # 环境变量示例
└── README.md            # 项目说明
```

## 4. 前端实现

### 4.1 核心组件

1. **FileUploader组件**：
   - 支持文件选择和拖拽上传
   - 显示上传进度
   - 验证文件格式（mp3、mp4、m4a）

2. **StatusDisplay组件**：
   - 显示当前处理状态
   - 提供进度条

3. **ResultDisplay组件**：
   - 显示识别结果文本
   - 提供复制按钮

### 4.2 状态管理

使用React Context API管理全局状态，包括：
- 上传状态
- 识别状态
- 识别结果
- 错误信息

### 4.3 API调用

前端通过Axios调用后端API：
- POST /api/upload：上传音频文件
- GET /api/recognize：获取识别结果

## 5. 后端实现

### 5.1 核心模块

1. **文件上传模块**：
   - 接收前端上传的文件
   - 验证文件格式
   - 保存到临时目录

2. **音频识别模块**：
   - 读取音频文件
   - 调用火山引擎API
   - 处理API响应
   - 轮询识别结果

3. **路由模块**：
   - 定义API端点
   - 处理请求和响应

### 5.2 火山引擎API调用

1. **认证**：
   - 使用Access Key和Secret Key进行认证
   - 生成签名

2. **API调用**：
   - 调用录音文件识别API，启用说话人识别功能
   - 轮询识别结果
   - 解析识别结果，处理说话人信息

## 6. 环境变量

后端需要配置以下环境变量：
- `VOLCENGINE_ACCESS_KEY`：火山引擎Access Key
- `VOLCENGINE_SECRET_KEY`：火山引擎Secret Key
- `VOLCENGINE_REGION`：火山引擎区域
- `TEMP_DIR`：临时文件存储目录
- `PORT`：服务器端口

## 7. 部署方案

### 7.1 本地开发
- 前端：`npm run dev`
- 后端：`uvicorn src.app:app --reload`

### 7.2 生产部署
- 前端：构建静态文件，部署到CDN或静态服务器
- 后端：部署到云服务器，配置环境变量

## 8. 性能优化

1. **文件上传优化**：
   - 使用分块上传
   - 显示上传进度

2. **API调用优化**：
   - 使用异步处理
   - 合理设置轮询间隔

3. **前端优化**：
   - 使用React.memo减少不必要的渲染
   - 合理使用useCallback和useMemo

## 9. 安全考虑

1. **文件验证**：
   - 验证文件格式
   - 限制文件大小

2. **API安全**：
   - 保护火山引擎API密钥
   - 实现请求速率限制

3. **数据安全**：
   - 临时文件定期清理
   - 不在日志中记录敏感信息