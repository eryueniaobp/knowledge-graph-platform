# 知识图谱平台 (Knowledge Graph Platform)

一个基于 **AI 自动提取** 的知识图谱构建与可视化平台。上传文件后，系统利用大语言模型自动识别文本中的实体和关系，存储到 Neo4j 图数据库，并通过 ECharts 进行交互式可视化展示。

![Knowledge Graph Demo](docs/demo.png)

## 技术栈

| 层级 | 技术 | 说明 |
|------|------|------|
| 图数据库 | Neo4j 5.15 (Docker) | 存储实体和关系 |
| 后端 | Python + Flask | REST API 服务 |
| 元数据存储 | SQLite | 项目管理和上传历史 |
| AI 提取 | OpenAI API (GPT-4.1-mini) | 自动实体关系抽取 |
| 前端 | Vue 3 + TypeScript | SPA 单页应用 |
| 图谱可视化 | ECharts (Graph) | 力导向图布局 |
| UI 组件 | Element Plus | 表单、对话框等 |

## 功能特性

**文件上传与解析**：支持 TXT、CSV、JSON、DOCX、PDF、XLSX、MD 等多种格式。系统自动解析文件内容，提取文本信息。

**AI 智能提取**：利用大语言模型从文本中自动识别实体（人物、组织、地点、事件等）和关系（属于、位于、合作等），无需手动标注。

**图谱定义说明**：用户可自定义需要提取的实体类型和关系类型，引导 AI 按照特定 schema 进行提取。

**交互式可视化**：基于 ECharts 力导向图，支持节点拖拽、缩放、聚焦高亮、分类图例等交互操作。

**项目管理**：支持多项目管理，每个项目独立维护图谱数据，可随时清空或追加数据。

**统计分析**：实时展示实体类型分布、关系类型分布等统计信息。

## 快速开始

### 前置条件

- Docker（用于运行 Neo4j）
- Python 3.11+
- Node.js 18+
- OpenAI API Key（或兼容的 API 服务）

### 1. 启动 Neo4j

```bash
docker run -d \
  --name neo4j \
  --network host \
  -e NEO4J_AUTH=neo4j/knowledge2024 \
  -e NEO4J_PLUGINS='["apoc"]' \
  --restart unless-stopped \
  neo4j:5.15.0
```

### 2. 启动后端

```bash
cd backend
pip install -r requirements.txt

# 设置环境变量
export NEO4J_URI=bolt://localhost:7687
export NEO4J_USER=neo4j
export NEO4J_PASS=knowledge2024
export OPENAI_API_KEY=your-api-key

python app.py
```

后端将在 `http://localhost:5000` 启动。

### 3. 启动前端

```bash
cd frontend/kg-frontend
pnpm install
pnpm run dev
```

前端将在 `http://localhost:3000` 启动，API 请求自动代理到后端。

### 4. 使用

1. 打开浏览器访问 `http://localhost:3000`
2. 点击「新建项目」，填写项目名称和可选的图谱定义说明
3. 在项目页面上传文件（支持多种格式）
4. 等待 AI 分析完成，图谱将自动展示
5. 可以拖拽节点、缩放画布、点击节点查看详情

## 项目结构

```
knowledge-graph-app/
├── backend/
│   ├── app.py              # Flask 后端主文件
│   ├── requirements.txt    # Python 依赖
│   ├── uploads/            # 上传文件存储
│   └── knowledge.db        # SQLite 数据库
├── frontend/
│   └── kg-frontend/
│       ├── src/
│       │   ├── api/        # API 服务层
│       │   ├── components/ # Vue 组件（KnowledgeGraph）
│       │   ├── views/      # 页面（Home、Project）
│       │   ├── router/     # 路由配置
│       │   └── main.ts     # 入口文件
│       ├── vite.config.ts  # Vite 配置
│       └── package.json
├── test_data/              # 测试数据
├── docker-compose.yml      # Docker Compose 配置
└── README.md
```

## API 接口

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/health` | 健康检查 |
| GET | `/api/projects` | 获取项目列表 |
| POST | `/api/projects` | 创建项目 |
| GET | `/api/projects/:id` | 获取项目详情 |
| PUT | `/api/projects/:id` | 更新项目 |
| DELETE | `/api/projects/:id` | 删除项目 |
| POST | `/api/projects/:id/upload` | 上传文件并提取图谱 |
| GET | `/api/projects/:id/uploads` | 获取上传历史 |
| GET | `/api/projects/:id/graph` | 获取图谱数据 |
| POST | `/api/projects/:id/graph/clear` | 清空图谱 |
| GET | `/api/projects/:id/stats` | 获取统计信息 |

## License

MIT
