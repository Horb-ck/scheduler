# 任务调度系统 - AI Agent 开发指南

## 项目概述

分布式任务调度系统，支持定时任务创建/暂停/恢复、多节点防重复执行、心跳检测与死锁恢复。

## 技术栈

- **后端**: FastAPI + APScheduler (AsyncIOScheduler)
- **前端**: 简单 HTML 三件套页面（static/index.html），通过 `/` 访问看板
- **数据持久化**: 双存储后端，通过 `STORAGE_BACKEND` 环境变量切换
  - `json`（默认）: JSON 文件存储，单节点开发模式
  - `postgresql`: PostgreSQL + SQLAlchemy async，分布式生产模式
- **Python**: >=3.12
- **配置管理**: pydantic-settings，支持 `.env` 文件

## 项目结构

```
scheduler/
├── main.py              # FastAPI 应用入口，lifespan 管理
├── config.py            # pydantic-settings 配置类
├── api/tasks.py         # API 路由层（/api/v1），依赖注入
├── models/
│   ├── enums.py         # 枚举：TaskStatus, ExecutionStatus, NodeStatus
│   └── task.py          # 数据模型：Task, TaskExecution, Node
├── schemas/task.py      # Pydantic 请求/响应 Schema
├── repositories/
│   ├── base.py          # BaseRepository 抽象基类（定义仓储契约）
│   ├── json_repository.py  # JSON 文件实现
│   ├── pg_repository.py    # PostgreSQL 实现
│   └── __init__.py      # 工厂函数 create_repository()
├── services/
│   ├── scheduler_service.py  # 调度器核心（APScheduler 封装）
│   └── task_service.py       # 任务业务逻辑层
├── distributed/lock.py  # 分布式锁管理器（心跳/死锁检测/节点清理）
├── db/schema.sql        # PostgreSQL 建表脚本
├── static/index.html    # HTML 看板页面
└── tests/               # pytest 测试
```

## 架构设计

### 分层架构

API层(api/) → 服务层(services/) → 仓储层(repositories/) → 数据存储

- **API 层**: 只做参数校验和 HTTP 异常转换，不包含业务逻辑
- **服务层**: 业务逻辑核心，协调仓储和调度器
- **仓储层**: 通过 BaseRepository 抽象接口实现存储后端可替换

### 依赖注入

- `api/tasks.py` 中通过全局单例 + `Depends()` 实现
- 工厂模式：`create_repository()` 根据配置创建对应仓储实例

### 调度执行流程

1. APScheduler 按 cron 触发 → `SchedulerService._execute_task()`
2. 检查任务状态是否为 ACTIVE
3. 尝试分布式锁 `try_lock_task()`（防多节点重复执行）
4. 创建执行记录（status=RUNNING）
5. 执行任务（当前为模拟 print）
6. 更新执行记录（SUCCESS/FAILED）
7. 释放锁 `unlock_task()`

### 分布式锁

- **选型决策**: 优先复用数据库行锁，不引入 Redis 等额外依赖
- PostgreSQL: `UPDATE ... WHERE locked_by IS NULL` 原子操作
- JSON: 内存锁（单节点，无实际分布式需求）
- 死锁恢复: `DistributedLockManager` 每 30 秒检测超时锁并释放
- 心跳: 每 10 秒发送，超时 30 秒标记节点离线

## API 端点

### 任务管理
- `POST   /api/v1/tasks`              创建任务
- `GET    /api/v1/tasks`              任务列表（支持 status 筛选、分页）
- `GET    /api/v1/tasks/{id}`         任务详情
- `PUT    /api/v1/tasks/{id}`         更新任务
- `DELETE /api/v1/tasks/{id}`         删除任务
- `POST   /api/v1/tasks/{id}/pause`   暂停任务
- `POST   /api/v1/tasks/{id}/resume`  恢复任务
- `POST   /api/v1/tasks/{id}/trigger` 手动触发
- `GET    /api/v1/tasks/{id}/executions` 执行记录

### 节点管理
- `GET  /api/v1/nodes`            节点列表
- `POST /api/v1/nodes/heartbeat`  节点心跳

### 看板
- `GET /`  HTML 看板页面

## 编码规范

- 中文注释和日志
- 枚举类继承 `str, Enum`，值使用小写英文（如 `active`, `paused`）
- 模型使用 Pydantic BaseModel，UUID 主键使用 `uuid4`
- 时区: 调度器使用 `Asia/Shanghai`
- 仓储方法均为 async
- JSON 仓储使用 `threading.Lock` 保证线程安全
- PostgreSQL 仓储使用 SQLAlchemy raw SQL（非 ORM）
- 代码分区使用 `# ── 标题 ───` 格式的注释分隔

## 运行方式

```bash
# 默认 JSON 模式启动
uvicorn main:app --reload

# PostgreSQL 模式
STORAGE_BACKEND=postgresql uvicorn main:app --reload
```

## 测试

```bash
pytest                    # 运行全部测试
pytest tests/test_repository.py    # 仓储层测试
pytest tests/test_task_service.py  # 服务层测试
pytest tests/test_task_api.py      # API 集成测试
```

测试默认使用 JsonRepository + 临时文件，不依赖 PostgreSQL。