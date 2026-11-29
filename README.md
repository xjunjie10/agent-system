# 领域知识个性化生成与多智能体协同决策系统

## 项目简介

面向 CNC 数控加工垂直领域的个性化学习平台，采用 **6 Agent 协同架构**，通过 LangGraph 有向图编排、双视角审核纠偏、RAG 知识溯源、苏格拉底式追问等策略，为不同水平的学习者自动生成定制化学习资源，形成「诊断 → 学习 → 考核 → 推进」的完整学习闭环。配套 B 端管理后台，支持学员管理、机台使用审批、知识库管理。

### 核心指标

| 指标 | 目标 | 验证方法 |
|------|------|----------|
| 知识谬误率 | < 5% | RAG 知识库逐条比对，持久化快照 |
| 难度匹配准确率 | >= 85% | 学情诊断 + 4 级难度自适应 |
| 知识点覆盖率 | >= 90% | RAG 检索 + 关键词模糊匹配 |

### 系统架构

```
┌─────────────────────────────────────────────────────┐
│              C 端学习平台 (Vue 3 + Vite SPA)           │
│  首页 │ 学情画像 │ Agent协同 │ 学习报告 │ 答题考核      │
├─────────────────────────────────────────────────────┤
│                  B 端管理后台 (Vue 3 + Naive UI)        │
│  数据看板 │ 学员管理 │ 审批管理 │ 系统设置               │
├─────────────────────────────────────────────────────┤
│                  API 网关层 (FastAPI)                  │
│  认证 │ 画像 │ 生成 │ 反馈 │ 学习路径 │ 试题 │ 管理接口  │
├─────────────────────────────────────────────────────┤
│              多 Agent 协同编排层 (LangGraph)             │
│  学情诊断 → 路径规划 → 知识生成 → 审核纠偏 → 试题生成     │
│                       ↕ 决策调度 ↕                     │
├─────────────────────────────────────────────────────┤
│                     基础设施层                         │
│   LLM (OpenAI 兼容)  │  ChromaDB  │  PostgreSQL │  Redis │
└─────────────────────────────────────────────────────┘
```

---

## 环境要求

**Docker 部署（推荐）**：仅需 Docker Desktop（自带 compose），数据库 / Redis / 网关全部容器化，无需本机安装其余依赖。

**本地开发部署**：

| 软件 | 版本 | 说明 |
|------|------|----------|
| uv | 0.12+ | Python 环境与依赖管理（自动提供 Python 3.11+，替代 conda/pip） |
| Node.js | 18+ | 前端构建环境 |
| pnpm | 8+ | 包管理器 |
| PostgreSQL | 17+ | 关系数据库 |
| Redis | 7.0+ | 缓存与会话（不可用时自动降级） |

### API Key

| 服务 | 用途 | 密钥来源 |
|------|------|----------|
| LLM（OpenAI 兼容） | 大语言模型 | 系统环境变量 `DEEPSEEK_API_KEY`（config.py 校验器自动映射到 `LLM_API_KEY`） |
| 嵌入模型（OpenAI 兼容） | 文本嵌入 | 系统环境变量 `QWEN_API_KEY`（自动映射到 `EMBEDDING_API_KEY`） |

默认端点：LLM 走 DeepSeek（`deepseek-flash`），嵌入走千问 maas 聚合端点（`qwen3.7-text-embedding-flash`，1024 维）。两者均为 OpenAI 兼容协议，可在 `.env` / `.env.docker` 中替换为任意兼容平台（DashScope、Kimi、GLM、MiniMax 等）；也支持在配置文件中直接填写 `LLM_API_KEY` / `EMBEDDING_API_KEY` 作为回退（环境变量优先）。

---

## 快速开始

### 1. 克隆项目

```bash
git clone <repository-url>
cd Agent
```

### 2. Docker 一键部署（推荐）

一条命令拉起 postgres + redis + 后端 + C/B 端前端 + nginx 网关（已实测真实 API 模式全链路可行）。

```bash
# 从模板生成配置
cp .env.docker.example .env.docker
```

编辑 `.env.docker`，二选一：

- **真实 API 模式**：`MOCK_MODE=false`、`RUN_SETUP=true`（仅首次启动需要），并提供密钥
  `DEEPSEEK_API_KEY=sk-...`（LLM）与 `QWEN_API_KEY=sk-...`（嵌入）——写在 `.env.docker` 里或放在系统环境变量均可（compose 会透传同名环境变量）
- **零依赖演示**：保持 `MOCK_MODE=true`、`RUN_SETUP=false`，无需任何 Key

```bash
docker compose --env-file .env.docker up -d --build
```

首次启动时 `RUN_SETUP=true` 会自动执行幂等初始化：建表 → 创建管理员 → 知识库向量索引同步（索引已有且文档未变化时重复启动不再消耗嵌入 API）。

| 服务 | 地址 |
|------|------|
| C 端（学员端） | http://localhost:8080 |
| B 端（管理后台） | http://localhost:8080/admin/ （admin / admin123） |
| API 文档（直连后端） | http://localhost:8000/docs |

常用运维：

```bash
docker compose --env-file .env.docker ps             # 各服务状态
docker compose --env-file .env.docker logs -f backend
docker compose --env-file .env.docker down           # 停止（数据卷保留，索引与账号不丢）
```

> 国内无代理网络：拉取基础镜像建议为 Docker 配置 registry-mirrors（见「常见问题」）；镜像构建内的 apt / PyPI 已内置清华 TUNA 加速，无需额外配置。

### 3. 本地开发部署（后端）

```bash
cd backend

# 安装依赖（自动创建 .venv，版本由 uv.lock 锁定）
uv sync

# 配置环境变量
cp .env.example .env
# 密钥建议放系统环境变量（DEEPSEEK_API_KEY / QWEN_API_KEY，自动映射）；
# 如走文件回退则填 LLM_API_KEY 和 EMBEDDING_API_KEY
# 可选：修改 LLM_BASE_URL / LLM_MODEL / EMBEDDING_BASE_URL / EMBEDDING_MODEL 切换平台

# 一键初始化（建表 + 创建管理员 + 构建知识库索引）
uv run python setup.py

# 启动服务
uv run uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

访问 http://localhost:8000/docs 查看 API 文档。

### 4. 本地开发部署（前端）

```bash
# C 端（学员端）
cd user-frontend
pnpm install
pnpm dev          # http://localhost:3000，/api 与 /ws 由 vite 代理到 8000

# B 端（管理后台）
cd admin-frontend
pnpm install
pnpm dev          # http://localhost:5173
```

管理员初始账号：`admin` / `admin123`

---

## 项目结构

```
Agent/
├── backend/                     # 后端 FastAPI 服务
│   ├── app/
│   │   ├── agents/              # 6 个 AI Agent（学情诊断 / 路径规划 / 知识生成 / 审核纠偏 / 试题生成 / 决策调度）
│   │   ├── graph/               # LangGraph 工作流编排
│   │   ├── knowledge/           # RAG 知识库（ChromaDB）
│   │   ├── metrics/             # 谬误检测 + 指标计算
│   │   ├── mock/                # Mock 模式（MOCK_MODE=true 时使用）
│   │   ├── api/                 # API 路由
│   │   │   └── admin/           # B 端管理接口
│   │   ├── models/              # SQLAlchemy 数据模型
│   │   ├── core/                # 配置 / 认证 / 存储 / LLM
│   │   └── utils/               # 工具函数
│   ├── tests/                   # 单元测试
│   ├── main.py                  # 应用入口
│   ├── setup.py                 # 一键部署初始化
│   ├── pyproject.toml           # 依赖清单（uv 管理）
│   ├── uv.lock                  # 依赖锁定
│   └── .env.example
├── user-frontend/               # C 端 Vue 3 + Vite SPA 学习平台
│   ├── src/views/               # 页面路由（含知识图谱、答题练习、学习报告等）
│   ├── src/components/          # Vue 组件（Agent 可视化、雷达图、报告图表等）
│   ├── src/composables/         # 组合式函数（API / 认证 / WebSocket / 学习路径）
│   ├── src/utils/               # 工具函数
│   ├── Dockerfile               # 静态产物 → nginx（SPA history 回退）
│   └── vite.config.ts
├── admin-frontend/              # B 端 Vue 3 管理后台
│   ├── src/
│   │   ├── views/               # 页面视图（含知识图谱进度）
│   │   ├── api/                 # API 请求封装
│   │   ├── stores/              # Pinia 状态管理
│   │   ├── router/              # 路由配置
│   │   ├── layouts/             # 布局组件
│   │   └── utils/               # 工具函数
│   └── vite.config.ts
├── knowledge-base/              # 知识库 Markdown 文档（50+ 篇 CNC 领域文档）
│   └── cnc_domain/
│       ├── theory/              # 理论知识（数控基础 / 坐标系 / 切削理论 / G 代码等）
│       ├── practice/            # 实践操作（刀具选择 / 装夹 / CAM / 测量等）
│       └── standards/           # 标准规范（GB / ISO / 安全规程 / 质量控制等）
├── data/                        # 数据文件
└── tests/                       # 顶层测试脚本
```

---

## 管理员功能（B 端）

| 模块 | 功能 |
|------|------|
| 数据看板 | 学员总数、待审批数、今日活跃、知识点分布、学习趋势 |
| 学员管理 | 列表搜索/筛选/分页、详情查看（学习路径/知识掌握/答题记录/审批历史） |
| 审批管理 | 机台使用申请审批（通过/拒绝 + 理由）、审批日志 |
| 系统设置 | 知识库文件浏览/编辑/新建/删除、向量索引重建 |

---

## 测试

```bash
cd backend

# 运行全部测试
uv run pytest tests/ -v

# 特定模块
uv run pytest tests/test_agents.py -v
uv run pytest tests/test_ablation.py -v
uv run pytest tests/test_redis_store.py -v
uv run pytest tests/test_main.py -v
```

---

## 常见问题

### Redis 连接失败
系统自动降级为内存存储，单用户不受影响。多用户部署请确保 Redis 已启动。

### 知识库索引更新
修改知识库文档后，重新执行 `python setup.py`（Docker 部署：`docker compose --env-file .env.docker exec backend python setup.py`，幂等增量同步），或在 B 端「系统设置」中点击「重建索引」。

### PostgreSQL 连接失败
确保 `.env` 中数据库配置正确，或 PostgreSQL 服务已启动。

### Docker 镜像拉取失败 / 极慢
无代理网络下 Docker Hub 直连常不可达。在 Docker 配置（Docker Desktop → Settings → Docker Engine，即 `daemon.json`）中添加镜像加速并重启 Docker：

```json
"registry-mirrors": [
  "https://docker.1ms.run",
  "https://docker.m.daocloud.io",
  "https://docker.1panel.live",
  "https://hub.rat.dev"
]
```

### 切换 LLM 平台

系统通过 OpenAI 兼容接口调用 LLM，支持 DeepSeek、Kimi（月之暗面）、GLM（智谱）、Qwen（通义千问）、MiniMax 等任意平台。只需修改 `.env` 中以下三个变量：

```env
LLM_BASE_URL=https://api.moonshot.cn/v1   # 平台 API 地址
LLM_MODEL=moonshot-v1-8k                    # 模型名称
LLM_API_KEY=你的 API Key
```

### Mock 模式

开发调试时，可在 `.env` 中启用 Mock 模式，所有 LLM/嵌入调用返回本地模拟数据，不消耗 API 额度：

```env
MOCK_MODE=true
```

Mock 模式下学情诊断画像会**随职业方向 / 工作经验 / 技能自评自动分化**——不同岗位方向（操机工 / 调机工 / 编程师）与不同经验水平会得到不同的学习路径与阶段难度，便于演示个性化效果。

另可开启「严苛审核」以演示审核纠偏的重试回环（审核报出 critical 问题 → 打回重新生成 → 二次审核通过）：

```env
MOCK_MODE=true
MOCK_STRICT_REVIEW=true
```

---

## 安全说明（演示默认 vs 生产部署）

本项目为参赛演示定位，安全配置以「开箱即用」为优先，以下默认值仅限本地/演示环境：

- 管理员初始账号 `admin / admin123`（README 已公开标注，便于评审登录；可通过 `ADMIN_USERNAME` / `ADMIN_PASSWORD` 环境变量在初始化时覆盖）
- JWT 密钥使用代码内默认值；启动时输出提醒日志
- `.env.docker` 中的 `change-me-in-production-please` 为占位符，非真实密钥；各 API Key 留空并默认启用 `MOCK_MODE`

若用于真实生产部署，请完成以下检查清单：

1. 设置 `ENVIRONMENT=production` 并更换强随机 `JWT_SECRET_KEY`（未更换时系统将拒绝启动）
2. 通过 `ADMIN_PASSWORD` 环境变量初始化管理员强密码
3. 提供 `DEEPSEEK_API_KEY` / `QWEN_API_KEY`（或直接填写 `LLM_API_KEY` / `EMBEDDING_API_KEY`），关闭 `MOCK_MODE`
4. 为 PostgreSQL / Redis 设置强密码，收敛 `CORS_ORIGINS` 到实际域名，启用 HTTPS 反向代理
5. 建议补充（演示场景未实现）：JWT 刷新/滑动过期、密码强度策略、管理员首登强制改密、限流阈值按业务调整

---

## License

本项目基于 [MIT](LICENSE) 协议开源。
