from datetime import datetime
from uuid import UUID, uuid4

from pydantic import BaseModel, Field

from .enums import ExecutionStatus, NodeStatus, TaskStatus


class Task(BaseModel):
    """任务数据模型"""

    id: UUID = Field(default_factory=uuid4)
    name: str
    description: str = ""
    cron_expression: str
    status: TaskStatus = TaskStatus.ACTIVE
    locked_by: str | None = None
    locked_at: datetime | None = None
    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: datetime = Field(default_factory=datetime.now)


class TaskExecution(BaseModel):
    """任务执行记录"""

    id: UUID = Field(default_factory=uuid4)
    task_id: UUID
    node_id: str
    status: ExecutionStatus = ExecutionStatus.PENDING
    started_at: datetime | None = None
    finished_at: datetime | None = None
    result: str = ""
    error_message: str = ""


class Node(BaseModel):
    """节点数据模型"""

    id: str
    ip_address: str = ""
    status: NodeStatus = NodeStatus.ONLINE
    last_heartbeat: datetime = Field(default_factory=datetime.now)
