# 📚 RAG 知识库问答系统

上传文档，用自然语言提问，AI 基于文档内容流式回答——**自带来源引用**。

## ✨ 功能

- 📄 **文档上传**：支持 PDF / Word / Markdown / TXT
- 🔍 **语义检索**：向量化文档内容，精准匹配
- 💬 **智能问答**：基于检索到的文档片段生成答案
- ⚡ **流式输出**：逐字返回，打字机效果
- 📎 **来源引用**：每句回答标注出处
- 🗂️ **多知识库**：按主题隔离文档和对话
- 🐳 **一键部署**：Docker Compose 三服务编排

## 🏗️ 技术栈

| 层 | 技术 |
|---|------|
| 前端 | React + TypeScript + Vite + Nginx |
| 后端 | Python + FastAPI + LangChain |
| 向量库 | Qdrant |
| 元数据 | SQLite |
| LLM | DeepSeek / Claude / OpenAI（OpenAI 兼容接口） |
| Embedding | API 调用 / 本地关键词回退 |
| 部署 | Docker + Docker Compose |

## 🚀 快速开始

### 前置条件

- [Docker Desktop](https://www.docker.com/products/docker-desktop/)
- 一个 LLM API Key（[DeepSeek](https://platform.deepseek.com/) / [OpenAI](https://platform.openai.com/) 等）

### 1. 克隆项目

```bash
git clone https://github.com/xinhong-li999/ragzhishiku.git
cd rag-knowledge-base
```

### 2. 配置 API Key

```bash
cp .env.example .env
# 编辑 .env，填入你的 API Key
```

### 3. 一键启动

```bash
docker-compose up -d
```

### 4. 打开浏览器

```
http://localhost
```

## 📁 项目结构

```
rag-knowledge-base/
├── docker-compose.yml          # 三服务编排
├── .env.example                # 环境变量模板
├── backend/
│   ├── Dockerfile
│   ├── app/
│   │   ├── main.py             # FastAPI 入口
│   │   ├── config.py           # 配置管理
│   │   ├── routes/             # API 路由
│   │   │   ├── upload.py       #   文档上传
│   │   │   ├── chat.py         #   流式问答（SSE）
│   │   │   └── kb.py           #   知识库管理
│   │   ├── services/           # 核心逻辑
│   │   │   ├── parser.py       #   文档解析
│   │   │   ├── chunker.py      #   文本分块
│   │   │   ├── embedder.py     #   向量化
│   │   │   ├── qdrant_svc.py   #   向量检索
│   │   │   └── llm.py          #   LLM 调用
│   │   ├── models/schemas.py   # 数据模型
│   │   └── db/sqlite.py        # 元数据管理
│   └── requirements.txt
├── frontend/
│   ├── Dockerfile
│   ├── nginx.conf              # Nginx 反向代理
│   └── src/
│       ├── pages/ChatPage.tsx  # 主对话页面
│       ├── api/client.ts       # API 封装 + SSE 解析
│       └── index.css           # 全局样式
└── README.md
```

## 🔧 本地开发

如果不希望全部进 Docker，可以只在 Docker 里跑 Qdrant：

```bash
docker run -d -p 6333:6333 qdrant/qdrant:latest
```

然后：

```bash
# 后端
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000

# 前端（新终端）
cd frontend
npm install
npm run dev
```

## 📝 API 文档

启动后访问 `http://localhost:8000/docs` 查看 Swagger UI。

## 🤝 贡献

欢迎 Issue 和 PR。

## 📄 License

MIT
