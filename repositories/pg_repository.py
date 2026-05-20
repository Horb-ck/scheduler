from datetime import datetime, timedelta
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker

from models.enums import ExecutionStatus, NodeStatus, TaskStatus
from models.task import Node, Task, TaskExecution

from .base import BaseRepository


class PgRepository(BaseRepository):
    """基于 PostgreSQL 的仓储实现（分布式生产模式）"""

    def __init__(self, dsn: str):
        self._engine = create_async_engine(dsn, echo=False, pool_size=10, max_overflow=20)
        self._session_factory = sessionmaker(self._engine, class_=AsyncSession, expire_on_commit=False)

    async def close(self) -> None:
        await self._engine.dispose()

    def _session(self) -> AsyncSession:
        return self._session_factory()

    # ── Task 操作 ──────────────────────────────────────────

    async def create_task(self, task: Task) -> Task:
        async with self._session() as session:
            await session.execute(
                text("""
                    INSERT INTO tasks (id, name, description, cron_expression, status, locked_by, locked_at, created_at, updated_at)
                    VALUES (:id, :name, :description, :cron_expression, :status, :locked_by, :locked_at, :created_at, :updated_at)
                """),
                {
                    "id": str(task.id),
                    "name": task.name,
                    "description": task.description,
                    "cron_expression": task.cron_expression,
                    "status": task.status.value,
                    "locked_by": task.locked_by,
                    "locked_at": task.locked_at,
                    "created_at": task.created_at,
                    "updated_at": task.updated_at,
                },
            )
            await session.commit()
        return task

    async def get_task(self, task_id: UUID) -> Task | None:
        async with self._session() as session:
            result = await session.execute(
                text("SELECT * FROM tasks WHERE id = :id"), {"id": str(task_id)}
            )
            row = result.mappings().first()
            if row:
                return self._row_to_task(row)
        return None

    async def list_tasks(
        self, status: TaskStatus | None = None, offset: int = 0, limit: int = 100
    ) -> list[Task]:
        async with self._session() as session:
            query = "SELECT * FROM tasks"
            params: dict = {}
            if status:
                query += " WHERE status = :status"
                params["status"] = status.value
            query += " ORDER BY created_at DESC LIMIT :limit OFFSET :offset"
            params["limit"] = limit
            params["offset"] = offset
            result = await session.execute(text(query), params)
            return [self._row_to_task(row) for row in result.mappings().all()]

    async def count_tasks(self, status: TaskStatus | None = None) -> int:
        async with self._session() as session:
            query = "SELECT COUNT(*) as cnt FROM tasks"
            params: dict = {}
            if status:
                query += " WHERE status = :status"
                params["status"] = status.value
            result = await session.execute(text(query), params)
            return result.scalar_one()

    async def update_task(self, task: Task) -> Task:
        async with self._session() as session:
            await session.execute(
                text("""
                    UPDATE tasks SET name=:name, description=:description, cron_expression=:cron_expression,
                    status=:status, locked_by=:locked_by, locked_at=:locked_at, updated_at=:updated_at
                    WHERE id=:id
                """),
                {
                    "id": str(task.id),
                    "name": task.name,
                    "description": task.description,
                    "cron_expression": task.cron_expression,
                    "status": task.status.value,
                    "locked_by": task.locked_by,
                    "locked_at": task.locked_at,
                    "updated_at": task.updated_at,
                },
            )
            await session.commit()
        return task

    async def delete_task(self, task_id: UUID) -> bool:
        async with self._session() as session:
            result = await session.execute(
                text("DELETE FROM tasks WHERE id = :id"), {"id": str(task_id)}
            )
            await session.commit()
            return result.rowcount > 0

    # ── TaskExecution 操作 ────────────────────────────────

    async def create_execution(self, execution: TaskExecution) -> TaskExecution:
        async with self._session() as session:
            await session.execute(
                text("""
                    INSERT INTO task_executions (id, task_id, node_id, status, started_at, finished_at, result, error_message)
                    VALUES (:id, :task_id, :node_id, :status, :started_at, :finished_at, :result, :error_message)
                """),
                {
                    "id": str(execution.id),
                    "task_id": str(execution.task_id),
                    "node_id": execution.node_id,
                    "status": execution.status.value,
                    "started_at": execution.started_at,
                    "finished_at": execution.finished_at,
                    "result": execution.result,
                    "error_message": execution.error_message,
                },
            )
            await session.commit()
        return execution

    async def get_execution(self, execution_id: UUID) -> TaskExecution | None:
        async with self._session() as session:
            result = await session.execute(
                text("SELECT * FROM task_executions WHERE id = :id"), {"id": str(execution_id)}
            )
            row = result.mappings().first()
            if row:
                return self._row_to_execution(row)
        return None

    async def list_executions(
        self, task_id: UUID | None = None, offset: int = 0, limit: int = 100
    ) -> list[TaskExecution]:
        async with self._session() as session:
            query = "SELECT * FROM task_executions"
            params: dict = {"limit": limit, "offset": offset}
            if task_id:
                query += " WHERE task_id = :task_id"
                params["task_id"] = str(task_id)
            query += " ORDER BY started_at DESC LIMIT :limit OFFSET :offset"
            result = await session.execute(text(query), params)
            return [self._row_to_execution(row) for row in result.mappings().all()]

    async def count_executions(self, task_id: UUID | None = None) -> int:
        """统计执行记录数量"""
        async with self._engine.begin() as conn:
            if task_id:
                result = await conn.execute(
                    text("SELECT COUNT(*) FROM task_executions WHERE task_id = :task_id"),
                    {"task_id": str(task_id)}
                )
            else:
                result = await conn.execute(text("SELECT COUNT(*) FROM task_executions"))
            return result.scalar()

    async def update_execution(self, execution: TaskExecution) -> TaskExecution:
        async with self._session() as session:
            await session.execute(
                text("""
                    UPDATE task_executions SET status=:status, started_at=:started_at,
                    finished_at=:finished_at, result=:result, error_message=:error_message
                    WHERE id=:id
                """),
                {
                    "id": str(execution.id),
                    "status": execution.status.value,
                    "started_at": execution.started_at,
                    "finished_at": execution.finished_at,
                    "result": execution.result,
                    "error_message": execution.error_message,
                },
            )
            await session.commit()
        return execution

    # ── Node 操作 ─────────────────────────────────────────

    async def upsert_node(self, node: Node) -> Node:
        async with self._session() as session:
            await session.execute(
                text("""
                    INSERT INTO nodes (id, ip_address, status, last_heartbeat)
                    VALUES (:id, :ip_address, :status, :last_heartbeat)
                    ON CONFLICT (id) DO UPDATE SET
                        ip_address = EXCLUDED.ip_address,
                        status = EXCLUDED.status,
                        last_heartbeat = EXCLUDED.last_heartbeat
                """),
                {
                    "id": node.id,
                    "ip_address": node.ip_address,
                    "status": node.status.value,
                    "last_heartbeat": node.last_heartbeat,
                },
            )
            await session.commit()
        return node

    async def get_node(self, node_id: str) -> Node | None:
        async with self._session() as session:
            result = await session.execute(
                text("SELECT * FROM nodes WHERE id = :id"), {"id": node_id}
            )
            row = result.mappings().first()
            if row:
                return self._row_to_node(row)
        return None

    async def list_nodes(self) -> list[Node]:
        async with self._session() as session:
            result = await session.execute(text("SELECT * FROM nodes ORDER BY last_heartbeat DESC"))
            return [self._row_to_node(row) for row in result.mappings().all()]

    async def update_offline_nodes(self, timeout_seconds: int) -> int:
        async with self._session() as session:
            cutoff = datetime.now() - timedelta(seconds=timeout_seconds)
            result = await session.execute(
                text("""
                    UPDATE nodes SET status = 'offline'
                    WHERE status = 'online' AND last_heartbeat < :cutoff
                """),
                {"cutoff": cutoff},
            )
            await session.commit()
            return result.rowcount

    # ── 分布式锁操作（利用 PostgreSQL 行锁实现原子性） ────

    async def try_lock_task(self, task_id: UUID, node_id: str) -> bool:
        async with self._session() as session:
            result = await session.execute(
                text("""
                    UPDATE tasks SET locked_by = :node_id, locked_at = NOW()
                    WHERE id = :task_id AND locked_by IS NULL
                """),
                {"task_id": str(task_id), "node_id": node_id},
            )
            await session.commit()
            return result.rowcount > 0

    async def unlock_task(self, task_id: UUID, node_id: str) -> bool:
        async with self._session() as session:
            result = await session.execute(
                text("""
                    UPDATE tasks SET locked_by = NULL, locked_at = NULL
                    WHERE id = :task_id AND locked_by = :node_id
                """),
                {"task_id": str(task_id), "node_id": node_id},
            )
            await session.commit()
            return result.rowcount > 0

    async def release_dead_locks(self, timeout_seconds: int) -> int:
        async with self._session() as session:
            cutoff = datetime.now() - timedelta(seconds=timeout_seconds)
            result = await session.execute(
                text("""
                    UPDATE tasks SET locked_by = NULL, locked_at = NULL
                    WHERE locked_by IS NOT NULL AND locked_at < :cutoff
                """),
                {"cutoff": cutoff},
            )
            await session.commit()
            return result.rowcount

    # ── 辅助方法 ──────────────────────────────────────────

    @staticmethod
    def _row_to_task(row: dict) -> Task:
        return Task(
            id=row["id"] if isinstance(row["id"], UUID) else UUID(str(row["id"])),
            name=row["name"],
            description=row["description"],
            cron_expression=row["cron_expression"],
            status=TaskStatus(row["status"]),
            locked_by=row["locked_by"],
            locked_at=row["locked_at"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    @staticmethod
    def _row_to_execution(row: dict) -> TaskExecution:
        return TaskExecution(
            id=row["id"] if isinstance(row["id"], UUID) else UUID(str(row["id"])),
            task_id=row["task_id"] if isinstance(row["task_id"], UUID) else UUID(str(row["task_id"])),
            node_id=row["node_id"],
            status=ExecutionStatus(row["status"]),
            started_at=row["started_at"],
            finished_at=row["finished_at"],
            result=row["result"],
            error_message=row["error_message"],
        )

    @staticmethod
    def _row_to_node(row: dict) -> Node:
        return Node(
            id=row["id"],
            ip_address=row["ip_address"],
            status=NodeStatus(row["status"]),
            last_heartbeat=row["last_heartbeat"],
        )
