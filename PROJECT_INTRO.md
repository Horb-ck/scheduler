# 项目介绍

## 1. 项目是做什么的

这个项目是一个基于 FastAPI 和 APScheduler 的任务调度系统。简单说，它提供了一套接口和一个 HTML 看板，让用户可以创建定时任务、暂停/恢复任务、手动触发任务，并查看任务执行记录。

它不只是一个单机定时器。项目里已经设计了两套存储后端：默认的 JSON 文件存储适合本地开发和单节点演示；PostgreSQL 存储适合多节点部署。多节点场景下，多个服务实例可以共享同一个数据库，通过任务表里的锁字段避免同一个任务被多个节点重复执行。

从代码来看，这个项目比较适合内部运营系统、后台批处理平台、自动化任务管理后台这类场景。例如：每天固定时间发通知、每小时做数据备份、每周生成报表，或者给测试环境提供一个轻量的任务调度服务。

当前任务真正执行的部分还是模拟逻辑：`SchedulerService._execute_task()` 里主要是打印日志、等待 0.1 秒，然后写入成功记录。也就是说，调度框架、任务管理、执行记录、锁机制都已经搭好了，但具体“执行什么业务动作”还需要后续接入真实业务代码。

## 2. 项目整体结构

项目整体是一个比较清晰的后端分层结构，加一个原生 HTML/CSS/JavaScript 的看板页面。

```text
scheduler/
├── main.py                 # FastAPI 应用入口，负责生命周期管理和看板入口
├── config.py               # 配置管理，读取环境变量和 .env
├── api/                    # API 路由层
├── models/                 # 内部数据模型和枚举
├── schemas/                # 接口请求/响应 Schema
├── repositories/           # 数据访问层，包含 JSON 和 PostgreSQL 两种实现
├── services/               # 业务服务层和调度器封装
├── distributed/            # 节点心跳、死锁恢复、离线检测
├── db/                     # PostgreSQL 建表脚本和初始化数据
├── static/                 # 前端 HTML 看板
├── tests/                  # pytest 测试用例
├── data/                   # JSON 模式下的本地数据文件
├── pyproject.toml          # Python 项目配置和依赖声明
├── uv.lock                 # uv 锁文件
├── README.md               # 项目说明和快速启动
└── AGENTS.md               # 给 AI Agent 的开发说明
```

几个值得先看的文件：

- `README.md`：已有比较完整的功能介绍、启动命令、PostgreSQL 部署说明和 API 列表。
- `pyproject.toml`：声明项目依赖、Python 版本和测试配置。项目使用 Python 3.12+，`.python-version` 里也是 `3.12`。
- `main.py`：FastAPI 入口。启动时初始化仓储、调度服务、分布式锁管理器，并把活跃任务加载进 APScheduler。
- `config.py`：集中管理 `STORAGE_BACKEND`、`JSON_STORAGE_PATH`、PostgreSQL 连接信息、`NODE_ID`、心跳超时时间等配置。
- `static/index.html`：前端看板，没有使用 React/Vue 或打包工具，直接通过浏览器调用后端 API。

项目里没有看到 `requirements.txt`、`package.json`、`Dockerfile`、`docker-compose.yml`、`pom.xml`、`go.mod`、`Cargo.toml` 等文件；所以运行和依赖管理主要以 `pyproject.toml`、`uv.lock`、README 里的 `uv` 命令为准。

## 3. 主要第三方库介绍

### 3.1 运行时依赖

**FastAPI**

FastAPI 是项目的 Web 框架。`main.py` 创建应用实例，`api/tasks.py` 注册 REST API 路由。任务创建、查询、暂停、恢复、手动触发、节点心跳等接口都通过 FastAPI 暴露出去。

**Uvicorn**

Uvicorn 是 ASGI 服务，用来启动 FastAPI 应用。README 中推荐的启动命令是：

```bash
uv run uvicorn main:app --host 0.0.0.0 --port 8000
```

**APScheduler**

APScheduler 是核心调度引擎。`services/scheduler_service.py` 使用 `AsyncIOScheduler` 和 `CronTrigger.from_crontab()`，把数据库里的活跃任务注册成定时任务。它负责按照 cron 表达式触发任务执行。

**Pydantic / pydantic-settings**

Pydantic 被用来定义内部模型和接口 Schema，例如 `Task`、`TaskExecution`、`TaskCreate`、`TaskResponse` 等。`pydantic-settings` 被用在 `config.py` 里，从环境变量或 `.env` 文件加载配置。

**SQLAlchemy asyncio**

SQLAlchemy 的 async 能力被用在 `repositories/pg_repository.py`。这个项目没有使用 ORM 映射模型，而是通过 `text()` 写原生 SQL，再用 `AsyncSession` 执行。这样保留了 SQL 的直观性，也方便控制分布式锁相关的原子更新语句。

**asyncpg**

asyncpg 是 PostgreSQL 的异步驱动。`config.py` 里拼接的 DSN 是 `postgresql+asyncpg://...`，SQLAlchemy 通过它连接 PostgreSQL。

**aiosqlite**

`aiosqlite` 出现在 `pyproject.toml` 依赖里，但从当前代码搜索来看没有直接使用。它可能是预留给未来 SQLite 异步存储的，也可能是早期开发遗留依赖；这一点从现有代码无法完全确定。

### 3.2 开发、测试和构建相关依赖

**pytest**

项目的测试框架。`tests/` 下覆盖了仓储层、服务层和 API 集成测试。

**pytest-asyncio**

用于运行 async 测试。项目里的仓储方法、服务方法和 API 客户端都是异步的，所以测试大量使用 `@pytest.mark.asyncio` 和 `pytest_asyncio.fixture`。

**httpx**

API 集成测试中使用 `httpx.AsyncClient` 和 `ASGITransport` 直接请求 FastAPI app，不需要真的启动一个网络服务。

**hatchling**

`pyproject.toml` 里配置的构建后端是 hatchling。当前 README 主要讲运行和测试，没有看到发布包或构建制品相关的明确流程。

## 4. 核心代码说明

### 4.1 应用入口：`main.py`

`main.py` 是整个应用的入口文件。它主要做三件事：

1. 创建 FastAPI 应用。
2. 在 lifespan 启动阶段初始化 Repository、SchedulerService、DistributedLockManager。
3. 注册 API 路由，并把 `/` 映射到 `static/index.html` 看板页面。

启动流程大概是：

```text
FastAPI lifespan 启动
  -> get_repository()
  -> get_scheduler_service(repo)
  -> get_lock_manager(repo)
  -> scheduler.start()
  -> scheduler.load_active_tasks()
  -> lock_mgr.start()
```

这里的一个重点是：服务启动后，会从存储里查出所有 `active` 状态的任务，然后重新注册到 APScheduler。也就是说，只要任务数据还在，服务重启后活跃任务会自动恢复调度。

### 4.2 配置管理：`config.py`

`Settings` 继承自 `BaseSettings`，支持从环境变量和 `.env` 文件读取配置。主要配置包括：

- `STORAGE_BACKEND`：存储后端，默认 `json`，也支持 `postgresql`。
- `JSON_STORAGE_PATH`：JSON 存储文件路径，默认 `data/tasks.json`。
- `PG_HOST`、`PG_PORT`、`PG_USER`、`PG_PASSWORD`、`PG_DATABASE`：PostgreSQL 连接配置。
- `NODE_ID`：当前节点标识。默认使用机器名，也可以通过环境变量指定。
- `HEARTBEAT_TIMEOUT_SECONDS`：心跳超时时间，默认 30 秒。

`pg_dsn` 属性会把 PostgreSQL 配置拼成 SQLAlchemy async 使用的连接字符串。

### 4.3 API 层：`api/tasks.py`

这个文件负责所有 `/api/v1` 下的接口。它同时也实现了几个全局单例式的依赖注入函数：

- `get_repository()`
- `get_scheduler_service()`
- `get_task_service()`

API 层整体比较薄，主要负责：

- 接收请求参数。
- 调用 `TaskService` 或 Repository。
- 把内部模型转换成响应 Schema。
- 把业务异常转换成 HTTP 错误码。

任务相关接口包括创建、列表、详情、更新、删除、暂停、恢复、触发、查询执行记录。除此之外还有：

- `GET /api/v1/executions/today`：查询今天的执行记录，并统计成功、失败、运行中数量。
- `GET /api/v1/nodes`：查询节点列表。
- `POST /api/v1/nodes/heartbeat`：上报节点心跳。

### 4.4 数据模型：`models/` 和 `schemas/`

`models/enums.py` 定义了三个枚举：

- `TaskStatus`：`active`、`paused`、`deleted`
- `ExecutionStatus`：`pending`、`running`、`success`、`failed`
- `NodeStatus`：`online`、`offline`

`models/task.py` 定义内部数据模型：

- `Task`：任务本身，包含名称、描述、cron 表达式、状态、锁字段、创建更新时间。
- `TaskExecution`：一次执行记录，包含任务 ID、节点 ID、执行状态、开始/结束时间、结果和错误信息。
- `Node`：调度节点，包含节点 ID、IP、状态和最后心跳时间。

`schemas/task.py` 定义接口请求和响应模型。比如 `TaskCreate` 限制任务名必填、最长 200；`TaskListResponse` 包含分页信息；`TodayExecutionListResponse` 给看板首页的“今日执行记录”使用。

### 4.5 仓储层：`repositories/`

仓储层用 `BaseRepository` 定义了一组统一接口，让服务层不用关心底层到底是 JSON 文件还是 PostgreSQL。

`repositories/__init__.py` 里的 `create_repository()` 会根据 `settings.storage_backend` 创建不同实现：

```text
STORAGE_BACKEND=postgresql -> PgRepository
其他情况，包括默认值 json -> JsonRepository
```

`JsonRepository` 使用 `data/tasks.json` 一类文件保存数据，内部用 `threading.Lock` 保证文件读写时的线程安全。它适合本地开发、单节点演示和测试。

`PgRepository` 使用 SQLAlchemy async + 原生 SQL 操作 PostgreSQL。它负责真实分布式场景里的共享存储，包括任务表、执行记录表、节点表，以及基于数据库原子更新的任务锁。

仓储层提供的能力包括：

- 任务 CRUD 和分页查询。
- 执行记录创建、查询、更新、统计。
- 节点 upsert、查询、离线标记。
- 任务锁获取、释放、死锁释放。

### 4.6 服务层：`services/`

`TaskService` 是业务逻辑层，负责协调仓储和调度器。例如：

- 创建任务：先写入仓储，再添加到调度器。
- 更新任务：先更新数据，如果任务仍是 active，就刷新调度器里的 job。
- 删除任务：先从调度器移除，再删除仓储数据。
- 暂停任务：把状态改成 paused，然后从调度器移除。
- 恢复任务：把状态改回 active，然后重新注册到调度器。
- 手动触发：检查任务存在后调用调度器立即执行。

`SchedulerService` 是 APScheduler 的封装，也是任务执行流程的核心。它负责：

- 创建 `AsyncIOScheduler`，时区固定为 `Asia/Shanghai`。
- 把 cron 表达式转换成 APScheduler 的 `CronTrigger`。
- 启动时加载所有 active 任务。
- 执行任务时抢锁、写执行记录、更新成功/失败状态、释放锁。

目前的执行逻辑是模拟执行。如果要接真实业务，最应该看的就是 `SchedulerService._execute_task()`。

### 4.7 分布式管理：`distributed/lock.py`

`DistributedLockManager` 负责三个后台循环：

- 每 10 秒发送一次节点心跳。
- 每 30 秒释放超时未释放的任务锁。
- 每 30 秒把心跳超时的节点标记为离线。

这些后台任务在 FastAPI lifespan 启动时创建，在应用关闭时取消。它不直接实现锁的 SQL，而是调用 Repository 的 `upsert_node()`、`release_dead_locks()`、`update_offline_nodes()`。

### 4.8 数据库脚本：`db/`

`db/schema.sql` 是 PostgreSQL 建表脚本，包含三张表：

- `tasks`：任务表，也保存 `locked_by`、`locked_at` 锁字段。
- `task_executions`：执行记录表，外键关联任务。
- `nodes`：节点表，保存在线状态和最后心跳。

脚本还创建了几个索引，以及一个自动更新 `updated_at` 的触发器。

`db/init_data.sql` 提供一些测试任务、节点和执行记录，方便初始化后直接观察系统行为。

### 4.9 前端看板：`static/index.html`

前端是一个单文件页面，没有构建步骤。页面通过浏览器 `fetch()` 调用后端接口，主要功能包括：

- 展示统计卡片：总任务数、活跃任务、已暂停任务、今日执行数。
- 任务列表分页和状态筛选。
- 创建任务弹窗，并通过表单生成 cron 表达式。
- 暂停、恢复、触发、删除任务。
- 查看单个任务的执行记录。
- 查看今日所有任务执行记录。
- 显示在线节点数量。

它适合做一个内部管理看板，不需要额外前端开发环境，启动后直接访问 `/` 就能用。

### 4.10 测试：`tests/`

测试主要分三类：

- `test_repository.py`：测试 JSON 仓储，包括任务 CRUD、执行记录、节点、锁、死锁恢复。
- `test_task_service.py`：测试服务层逻辑，比如创建任务、暂停恢复、触发执行、异常场景。
- `test_task_api.py`：用 httpx 测 FastAPI 接口，不启动真实网络服务。

测试默认使用临时 JSON 文件，不依赖 PostgreSQL，所以本地跑起来比较轻。

## 5. 主要功能流程

### 5.1 创建一个定时任务

```text
浏览器或客户端 POST /api/v1/tasks
  -> api/tasks.py:create_task()
  -> TaskService.create_task()
  -> Repository.create_task()
  -> SchedulerService.add_task()
  -> APScheduler 注册 cron job
  -> 返回 TaskResponse
```

用户创建任务后，任务会立即进入存储，并被注册到内存中的调度器。只要状态是 `active`，后续 APScheduler 就会按 cron 表达式触发它。

### 5.2 定时任务自动执行

```text
APScheduler 到点触发
  -> SchedulerService._execute_task(task_id)
  -> Repository.get_task()
  -> 检查任务是否 active
  -> Repository.try_lock_task(task_id, node_id)
  -> Repository.create_execution(status=running)
  -> 执行业务逻辑（当前为模拟执行）
  -> Repository.update_execution(success 或 failed)
  -> Repository.unlock_task(task_id, node_id)
```

多节点部署时，关键点在 `try_lock_task()`。PostgreSQL 实现里使用：

```sql
UPDATE tasks SET locked_by = :node_id, locked_at = NOW()
WHERE id = :task_id AND locked_by IS NULL
```

这个更新要么成功锁住任务，要么因为已经被其他节点锁住而失败。这样可以避免多个节点重复执行同一个任务。

### 5.3 暂停和恢复任务

暂停任务时，服务层会把任务状态改成 `paused`，然后从 APScheduler 移除对应 job。恢复任务时，状态改回 `active`，再根据 cron 表达式重新注册 job。

这意味着暂停不是只在执行时跳过，而是直接不让调度器再触发这个任务。

### 5.4 手动触发任务

手动触发接口 `POST /api/v1/tasks/{id}/trigger` 最终会调用 `SchedulerService.trigger_task()`，它内部复用 `_execute_task()`。所以手动触发也会走同样的状态检查、抢锁、执行记录、释放锁流程。

### 5.5 节点心跳和死锁恢复

应用启动后，`DistributedLockManager` 会一直在后台运行：

- 心跳循环定期 upsert 当前节点。
- 离线检测把超过 `HEARTBEAT_TIMEOUT_SECONDS` 没有心跳的节点标记为 `offline`。
- 死锁检测释放长时间没有释放的任务锁。

这套机制是为了处理节点异常退出、任务执行中断、锁没有正常释放等情况。

## 6. 如何运行项目

### 6.1 安装依赖

README 里给出的依赖安装命令是：

```bash
uv sync --extra dev
```

项目已有 `uv.lock`，所以从现有配置来看，推荐用 `uv` 管理环境和依赖。

### 6.2 JSON 单节点模式启动

默认就是 JSON 存储模式：

```bash
uv run uvicorn main:app --host 0.0.0.0 --port 8000
```

启动后访问：

- 看板：`http://localhost:8000`
- OpenAPI 文档：`http://localhost:8000/docs`

JSON 数据默认写到 `data/tasks.json`。这个模式适合开发、演示和跑测试。

### 6.3 PostgreSQL 分布式模式启动

先创建数据库和用户，然后执行建表脚本：

```bash
PGPASSWORD=scheduler psql -h localhost -U scheduler -d scheduler -f db/schema.sql
```

可选：导入初始化数据：

```bash
PGPASSWORD=scheduler psql -h localhost -U scheduler -d scheduler -f db/init_data.sql
```

启动节点示例：

```bash
STORAGE_BACKEND=postgresql NODE_ID=node-a \
uv run uvicorn main:app --host 0.0.0.0 --port 8000
```

再启动第二个节点：

```bash
STORAGE_BACKEND=postgresql NODE_ID=node-b \
uv run uvicorn main:app --host 0.0.0.0 --port 8001
```

从代码和 README 来看，多节点需要共享同一个 PostgreSQL 数据库；否则锁和执行记录无法跨节点协同。

### 6.4 运行测试

README 里给出的测试命令是：

```bash
uv run pytest tests/ -v
```

也可以只跑某个测试文件：

```bash
uv run pytest tests/test_repository.py -v
uv run pytest tests/test_task_service.py -v
uv run pytest tests/test_task_api.py -v
```

测试默认使用 `JsonRepository` 和临时文件，不需要 PostgreSQL。

### 6.5 构建项目

`pyproject.toml` 配置了 hatchling 作为构建后端，但 README 没有给出明确的打包或发布命令。可以确定的是项目支持 Python 包构建配置；至于是否真的用于发布，目前从项目文件里看不确定。

## 7. 适合新同学关注的重点

第一，先理解“API 层 -> 服务层 -> 仓储层”的分层。大多数业务改动不应该直接写在 API 里，而是放到 `services/`，再通过 `repositories/` 访问数据。

第二，重点看 `SchedulerService._execute_task()`。这是任务真正执行时的主链路，后续如果要接入真实任务动作、失败重试、超时控制、任务参数、回调通知，大概率都要围绕这里扩展。

第三，理解 JSON 和 PostgreSQL 两种仓储的差别。JSON 模式方便开发，但分布式锁只适合单节点；真正多节点防重复执行依赖 PostgreSQL 的原子更新。

第四，注意 cron 表达式目前主要依赖 APScheduler 校验。接口 Schema 只要求字符串，没有做很强的格式校验；如果要做成面向普通用户的稳定产品，可以在创建/更新任务时提前校验 cron，返回更友好的错误。

第五，看板页面是单文件实现，改起来很直接，但也意味着前端逻辑、样式、模板都集中在 `static/index.html`。如果功能继续变多，后续可能需要拆分或引入更系统的前端结构。

第六，当前执行动作是模拟的。项目已经有调度、锁、记录、节点管理这些基础设施，但“任务要执行什么”还没有抽象成可配置的任务类型或插件机制。这是后续扩展时最值得设计的地方。
