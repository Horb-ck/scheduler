from abc import ABC, abstractmethod
from uuid import UUID

from models.enums import ExecutionStatus, NodeStatus, TaskStatus
from models.task import Node, Task, TaskExecution


class BaseRepository(ABC):
    """抽象仓储接口 - 定义所有数据操作契约"""

    # ── Task 操作 ──────────────────────────────────────────

    @abstractmethod
    async def create_task(self, task: Task) -> Task:
        """创建任务"""

    @abstractmethod
    async def get_task(self, task_id: UUID) -> Task | None:
        """获取单个任务"""

    @abstractmethod
    async def list_tasks(
        self, status: TaskStatus | None = None, offset: int = 0, limit: int = 100
    ) -> list[Task]:
        """获取任务列表，支持状态筛选和分页"""

    @abstractmethod
    async def count_tasks(self, status: TaskStatus | None = None) -> int:
        """统计任务数量"""

    @abstractmethod
    async def update_task(self, task: Task) -> Task:
        """更新任务"""

    @abstractmethod
    async def delete_task(self, task_id: UUID) -> bool:
        """删除任务"""

    # ── TaskExecution 操作 ────────────────────────────────

    @abstractmethod
    async def create_execution(self, execution: TaskExecution) -> TaskExecution:
        """创建执行记录"""

    @abstractmethod
    async def get_execution(self, execution_id: UUID) -> TaskExecution | None:
        """获取单条执行记录"""

    @abstractmethod
    async def list_executions(
        self, task_id: UUID | None = None, offset: int = 0, limit: int = 100
    ) -> list[TaskExecution]:
        """获取执行记录列表"""

    @abstractmethod
    async def count_executions(self, task_id: UUID | None = None) -> int:
        """统计执行记录数量"""

    @abstractmethod
    async def update_execution(self, execution: TaskExecution) -> TaskExecution:
        """更新执行记录"""

    # ── Node 操作 ─────────────────────────────────────────

    @abstractmethod
    async def upsert_node(self, node: Node) -> Node:
        """创建或更新节点"""

    @abstractmethod
    async def get_node(self, node_id: str) -> Node | None:
        """获取节点信息"""

    @abstractmethod
    async def list_nodes(self) -> list[Node]:
        """获取所有节点"""

    @abstractmethod
    async def update_offline_nodes(self, timeout_seconds: int) -> int:
        """将心跳超时的节点标记为离线，返回更新的数量"""

    # ── 分布式锁操作 ──────────────────────────────────────

    @abstractmethod
    async def try_lock_task(self, task_id: UUID, node_id: str) -> bool:
        """尝试锁定任务（原子操作），成功返回 True"""

    @abstractmethod
    async def unlock_task(self, task_id: UUID, node_id: str) -> bool:
        """释放任务锁，只有锁持有者才能释放"""

    @abstractmethod
    async def release_dead_locks(self, timeout_seconds: int) -> int:
        """释放超时未释放的锁（死锁恢复），返回释放数量"""
