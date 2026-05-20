import json
import threading
from datetime import datetime, timedelta
from pathlib import Path
from uuid import UUID

from models.enums import ExecutionStatus, NodeStatus, TaskStatus
from models.task import Node, Task, TaskExecution

from .base import BaseRepository


class JsonRepository(BaseRepository):
    """基于 JSON 文件的仓储实现（单节点开发模式）"""

    def __init__(self, storage_path: str = "data/tasks.json"):
        self._path = Path(storage_path)
        self._lock = threading.Lock()
        self._data: dict = {"tasks": [], "executions": [], "nodes": []}
        self._load()

    def _load(self) -> None:
        """从文件加载数据"""
        if self._path.exists():
            with open(self._path) as f:
                self._data = json.load(f)
        else:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            self._save()

    def _save(self) -> None:
        """持久化数据到文件"""
        self._path.parent.mkdir(parents=True, exist_ok=True)
        with open(self._path, "w") as f:
            json.dump(self._data, f, default=str, indent=2, ensure_ascii=False)

    # ── Task 操作 ──────────────────────────────────────────

    async def create_task(self, task: Task) -> Task:
        with self._lock:
            self._data["tasks"].append(task.model_dump(mode="json"))
            self._save()
        return task

    async def get_task(self, task_id: UUID) -> Task | None:
        with self._lock:
            for t in self._data["tasks"]:
                if t["id"] == str(task_id):
                    return Task(**t)
        return None

    async def list_tasks(
        self, status: TaskStatus | None = None, offset: int = 0, limit: int = 100
    ) -> list[Task]:
        with self._lock:
            tasks = self._data["tasks"]
            if status:
                tasks = [t for t in tasks if t["status"] == status.value]
            return [Task(**t) for t in tasks[offset : offset + limit]]

    async def count_tasks(self, status: TaskStatus | None = None) -> int:
        with self._lock:
            tasks = self._data["tasks"]
            if status:
                tasks = [t for t in tasks if t["status"] == status.value]
            return len(tasks)

    async def update_task(self, task: Task) -> Task:
        with self._lock:
            for i, t in enumerate(self._data["tasks"]):
                if t["id"] == str(task.id):
                    self._data["tasks"][i] = task.model_dump(mode="json")
                    self._save()
                    return task
        raise ValueError(f"Task {task.id} not found")

    async def delete_task(self, task_id: UUID) -> bool:
        with self._lock:
            before = len(self._data["tasks"])
            self._data["tasks"] = [t for t in self._data["tasks"] if t["id"] != str(task_id)]
            if len(self._data["tasks"]) < before:
                self._save()
                return True
        return False

    # ── TaskExecution 操作 ────────────────────────────────

    async def create_execution(self, execution: TaskExecution) -> TaskExecution:
        with self._lock:
            self._data["executions"].append(execution.model_dump(mode="json"))
            self._save()
        return execution

    async def get_execution(self, execution_id: UUID) -> TaskExecution | None:
        with self._lock:
            for e in self._data["executions"]:
                if e["id"] == str(execution_id):
                    return TaskExecution(**e)
        return None

    async def list_executions(
        self, task_id: UUID | None = None, offset: int = 0, limit: int = 100
    ) -> list[TaskExecution]:
        with self._lock:
            execs = self._data["executions"]
            if task_id:
                execs = [e for e in execs if e["task_id"] == str(task_id)]
            # 按 started_at 倒序
            execs = sorted(execs, key=lambda e: e.get("started_at") or "", reverse=True)
            return [TaskExecution(**e) for e in execs[offset : offset + limit]]

    async def count_executions(self, task_id: UUID | None = None) -> int:
        """统计执行记录数量"""
        with self._lock:
            execs = self._data.get("executions", [])
            if task_id:
                execs = [e for e in execs if e["task_id"] == str(task_id)]
            return len(execs)

    async def update_execution(self, execution: TaskExecution) -> TaskExecution:
        with self._lock:
            for i, e in enumerate(self._data["executions"]):
                if e["id"] == str(execution.id):
                    self._data["executions"][i] = execution.model_dump(mode="json")
                    self._save()
                    return execution
        raise ValueError(f"Execution {execution.id} not found")

    # ── Node 操作 ─────────────────────────────────────────

    async def upsert_node(self, node: Node) -> Node:
        with self._lock:
            for i, n in enumerate(self._data["nodes"]):
                if n["id"] == node.id:
                    self._data["nodes"][i] = node.model_dump(mode="json")
                    self._save()
                    return node
            self._data["nodes"].append(node.model_dump(mode="json"))
            self._save()
        return node

    async def get_node(self, node_id: str) -> Node | None:
        with self._lock:
            for n in self._data["nodes"]:
                if n["id"] == node_id:
                    return Node(**n)
        return None

    async def list_nodes(self) -> list[Node]:
        with self._lock:
            return [Node(**n) for n in self._data["nodes"]]

    async def update_offline_nodes(self, timeout_seconds: int) -> int:
        with self._lock:
            cutoff = datetime.now() - timedelta(seconds=timeout_seconds)
            count = 0
            for i, n in enumerate(self._data["nodes"]):
                if n["status"] == NodeStatus.ONLINE.value:
                    last_hb = n.get("last_heartbeat", "")
                    if last_hb:
                        try:
                            hb_time = datetime.fromisoformat(last_hb)
                            if hb_time < cutoff:
                                self._data["nodes"][i]["status"] = NodeStatus.OFFLINE.value
                                count += 1
                        except (ValueError, TypeError):
                            pass
            if count:
                self._save()
        return count

    # ── 分布式锁操作（JSON模式为单节点，使用内存锁） ──────

    async def try_lock_task(self, task_id: UUID, node_id: str) -> bool:
        with self._lock:
            for t in self._data["tasks"]:
                if t["id"] == str(task_id):
                    if t.get("locked_by") is None:
                        t["locked_by"] = node_id
                        t["locked_at"] = datetime.now().isoformat()
                        self._save()
                        return True
                    return False
        return False

    async def unlock_task(self, task_id: UUID, node_id: str) -> bool:
        with self._lock:
            for t in self._data["tasks"]:
                if t["id"] == str(task_id):
                    if t.get("locked_by") == node_id:
                        t["locked_by"] = None
                        t["locked_at"] = None
                        self._save()
                        return True
                    return False
        return False

    async def release_dead_locks(self, timeout_seconds: int) -> int:
        with self._lock:
            cutoff = datetime.now() - timedelta(seconds=timeout_seconds)
            count = 0
            for t in self._data["tasks"]:
                if t.get("locked_by") and t.get("locked_at"):
                    try:
                        locked_time = datetime.fromisoformat(t["locked_at"])
                        if locked_time < cutoff:
                            t["locked_by"] = None
                            t["locked_at"] = None
                            count += 1
                    except (ValueError, TypeError):
                        t["locked_by"] = None
                        t["locked_at"] = None
                        count += 1
            if count:
                self._save()
        return count
