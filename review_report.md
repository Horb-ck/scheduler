# Scheduler 项目代码审查报告

**结论：存在 1 个严重问题、1 个中等问题，建议在上线前修复；整体架构清晰、功能边界与已知限制基本一致。**
## 严重问题（必须修复）

### 1. /executions/today 接口缺少 ExecutionStatus 导入导致运行时错误
[api/tasks.py#L166-L210](/root/code/scheduler/api/tasks.py)

**问题描述**：`get_today_executions` 在统计成功/失败/运行中数量时使用了 `ExecutionStatus.SUCCESS`、`FAILED`、`RUNNING`，但文件顶部只从 `models.enums` 导入了 `TaskStatus`，未导入 `ExecutionStatus`。一旦调用该接口，Python 会抛出 NameError: name ExecutionStatus is not defined，接口返回 500。

**改进建议**：在文件顶部补充 `ExecutionStatus` 的导入即可。示例：
```python
from models.enums import TaskStatus, ExecutionStatus
```

## 中等问题（应尽快修复）

### 2. 执行记录总数通过 list_executions(limit=999999) 计算，扩展性较差
[services/task_service.py#L121-L125](/root/code/scheduler/services/task_service.py)  
[api/tasks.py#L147-L160](/root/code/scheduler/api/tasks.py)

**问题描述**：`TaskService.get_executions` 和 `get_task_executions` 接口为了拿到执行记录总数，都会再次调用 `list_executions(task_id=..., offset=0, limit=999999)` 将该任务的所有执行记录读入内存。随着单个任务执行次数增加，这种做法会导致查询时间和内存占用线性甚至超出预期增长，大数据量场景可能拖慢接口甚至拖垮进程。测试报告中也已将此列为已知限制。

**改进建议**：在仓储层增加专门的计数接口，避免拉全量数据。例如：
```python
class BaseRepository(ABC):
    async def count_executions(self, task_id: UUID | None = None) -> int: ...
```
JSON 与 PostgreSQL 实现中分别用本地计数或 `SELECT COUNT(*)` 实现，然后：
```python
executions = await repo.list_executions(task_id=task_id, offset=offset, limit=limit)
total = await repo.count_executions(task_id=task_id)
```

## 建议（可酌情采纳）

当前代码在架构分层、错误处理和并发控制上整体质量较高，本次仅针对确定会在运行时造成问题或明显影响扩展性的点给出上述两条建议。测试报告中提到的其他已知限制（JSON 模式仅单节点、看板未做鉴权、任务执行逻辑为 print 模拟等）与代码实现基本一致，可作为后续迭代时的优化方向。

## 总体评价

- **架构合理性**：整体分层清晰，`models` → `repositories` → `services` → `api` → `main` 的依赖方向单向，仓储通过 `BaseRepository` 抽象和 `create_repository` 工厂支持 JSON 与 PostgreSQL 双后端切换；`SchedulerService` 与 `DistributedLockManager` 将调度与分布式协调逻辑从业务与 API 中很好地抽离出来。
- **代码质量**：核心逻辑实现简洁直接，仓储、服务和 API 层之间职责划分清晰，异常通过 `ValueError` 与 `HTTPException` 在边界处转换，测试用例对 JSON 仓储、任务服务以及主要任务 API 做了良好的行为覆盖。
- **错误处理与并发安全**：任务不存在、状态不合法等场景均有明确异常；JSON 后端通过进程内锁保证并发访问安全，PostgreSQL 后端通过原子更新实现分布式锁，加之 `DistributedLockManager` 的心跳与死锁恢复，整体防重复执行机制在测试与手工分布式验证中表现稳定。
- **性能与配置管理**：除了上文提到的执行记录计数方式外，其余查询均有合理的 `offset/limit` 限制；`config.Settings` 对 JSON/PG 双模式和节点心跳参数做了集中配置，便于在不同环境间切换。

## 代码概览与主要实现点

- 使用 FastAPI 提供 REST API，APScheduler 负责基于 cron 表达式的定时调度，`SchedulerService` 负责从仓储加载活跃任务并将其注册进调度器。
- 仓储层通过 `BaseRepository` 抽象统一了任务、执行记录、节点和分布式锁相关操作，分别提供 JSON 文件实现（单机开发模式）和 PostgreSQL 实现（生产分布式模式）。
- `TaskService` 封装了任务的创建、更新、删除、暂停/恢复与手动触发逻辑，并与 `SchedulerService` 协作保证调度器与存储中任务状态的一致性。
- `DistributedLockManager` 通过周期性心跳、死锁释放和离线节点标记，配合仓储中的锁实现，确保多节点间同一任务在同一时间只会被一个节点执行。
- 自动化测试覆盖了 JSON 仓储的增删改查与锁语义、任务服务的主要业务流程以及任务 API 的典型用例，结合测试报告中的手工分布式验证，为当前版本提供了较高的信心。
