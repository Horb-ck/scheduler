# 任务调度系统 (Scheduler)

基于 FastAPI + APScheduler 的分布式任务调度系统，支持定时任务的创建与管理、暂停/恢复、多节点防重复执行，并提供可视化 HTML 看板。

## 功能特性

- **定时调度**: 支持 Cron 表达式，可视化「定闹钟」式创建界面
- **任务管理**: 创建、更新、删除、暂停、恢复、手动触发
- **执行记录**: 完整的任务执行历史，含状态、耗时、结果
- **分布式调度**: PostgreSQL 行锁实现多节点防重复执行
- **节点管理**: 心跳检测、离线标记、死锁自动恢复
- **双存储后端**: JSON（单节点开发） / PostgreSQL（分布式生产），工厂模式一键切换
- **HTML 看板**: 任务列表、今日执行记录、统计卡片、OpenAPI 文档

## 项目结构

```
scheduler/
├── main.py                          # FastAPI 应用入口
├── config.py                        # pydantic-settings 配置管理
├── models/
│   ├── enums.py                     # TaskStatus / ExecutionStatus / NodeStatus
│   └── task.py                      # Task / TaskExecution / Node 数据模型
├── schemas/task.py                  # Pydantic 请求/响应模型
├── repositories/
│   ├── base.py                      # 抽象仓储接口
│   ├── json_repository.py           # JSON 文件实现（单节点开发）
│   └── pg_repository.py             # PostgreSQL 实现（分布式生产）
├── services/
│   ├── scheduler_service.py         # APScheduler 集成 + 任务执行逻辑
│   └── task_service.py              # 任务业务逻辑
├── api/tasks.py                     # REST API 路由（11 个接口）
├── distributed/lock.py              # 分布式锁管理器（心跳/死锁检测）
├── db/
│   ├── schema.sql                   # PostgreSQL 建表 SQL
│   └── init_data.sql                # 测试初始化数据
├── static/index.html                # HTML 看板
└── tests/                           # 37 个自动化测试
```

## Quick Start

### 1. 安装依赖

```bash
uv sync --extra dev
```

### 2. 启动服务（JSON 单节点模式）

```bash
uv run uvicorn main:app --host 0.0.0.0 --port 8000
```

打开浏览器访问:

- 看板: http://localhost:8000
- API 文档: http://localhost:8000/docs

### 3. 创建第一个任务

```bash
curl -X POST http://localhost:8000/api/v1/tasks \
  -H "Content-Type: application/json" \
  -d '{"name": "每日邮件通知", "description": "每天9点发送邮件", "cron_expression": "0 9 * * *"}'
```

### 4. 手动触发任务

```bash
curl -X POST http://localhost:8000/api/v1/tasks/{task_id}/trigger
```

## 配置 PostgreSQL 分布式部署

### 1. 创建数据库

```bash
sudo -u postgres psql <<EOF
CREATE USER scheduler WITH PASSWORD 'scheduler';
CREATE DATABASE scheduler OWNER scheduler;
EOF
```

### 2. 初始化表结构

```bash
PGPASSWORD=scheduler psql -h localhost -U scheduler -d scheduler -f db/schema.sql
```

（可选）插入测试数据:

```bash
PGPASSWORD=scheduler psql -h localhost -U scheduler -d scheduler -f db/init_data.sql
```

### 3. 启动多个节点

节点 A:

```bash
STORAGE_BACKEND=postgresql NODE_ID=node-a \
uv run uvicorn main:app --host 0.0.0.0 --port 8000
```

节点 B:

```bash
STORAGE_BACKEND=postgresql NODE_ID=node-b \
uv run uvicorn main:app --host 0.0.0.0 --port 8001
```

多个节点共享同一个 PostgreSQL 数据库，通过行锁保证同一任务不会被重复执行。

### 4. 验证分布式防重复执行

```bash
# 同时向两个节点触发同一任务
TASK_ID="your-task-id"
curl -X POST http://localhost:8000/api/v1/tasks/$TASK_ID/trigger &
curl -X POST http://localhost:8001/api/v1/tasks/$TASK_ID/trigger &
wait

# 查看执行记录 — 应该只有 1 条
curl http://localhost:8000/api/v1/tasks/$TASK_ID/executions
```

## 配置项

通过环境变量或 `.env` 文件配置:

| 环境变量 | 默认值 | 说明 |
|----------|--------|------|
| `STORAGE_BACKEND` | `json` | 存储后端: `json` 或 `postgresql` |
| `JSON_STORAGE_PATH` | `data/tasks.json` | JSON 文件路径 |
| `PG_HOST` | `localhost` | PostgreSQL 主机 |
| `PG_PORT` | `5432` | PostgreSQL 端口 |
| `PG_USER` | `scheduler` | PostgreSQL 用户名 |
| `PG_PASSWORD` | `scheduler` | PostgreSQL 密码 |
| `PG_DATABASE` | `scheduler` | PostgreSQL 数据库名 |
| `NODE_ID` | 主机名 | 当前节点标识 |
| `HEARTBEAT_TIMEOUT_SECONDS` | `30` | 心跳超时时间（秒） |

## API 接口

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | /api/v1/tasks | 创建任务 |
| GET | /api/v1/tasks | 任务列表 |
| GET | /api/v1/tasks/{id} | 任务详情 |
| PUT | /api/v1/tasks/{id} | 更新任务 |
| DELETE | /api/v1/tasks/{id} | 删除任务 |
| POST | /api/v1/tasks/{id}/pause | 暂停任务 |
| POST | /api/v1/tasks/{id}/resume | 恢复任务 |
| POST | /api/v1/tasks/{id}/trigger | 手动触发 |
| GET | /api/v1/tasks/{id}/executions | 执行记录 |
| GET | /api/v1/nodes | 节点列表 |
| POST | /api/v1/nodes/heartbeat | 节点心跳 |

## 运行测试

```bash
uv run pytest tests/ -v
```

## 技术栈

- **Web 框架**: FastAPI
- **调度引擎**: APScheduler
- **数据层**: 工厂模式 (JSON / PostgreSQL)
- **ORM**: SQLAlchemy (async)
- **配置管理**: pydantic-settings
- **Python**: 3.12+
