from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

from models.enums import ExecutionStatus, NodeStatus, TaskStatus


# ── Task Schemas ──────────────────────────────────────────


class TaskCreate(BaseModel):
    """创建任务请求"""

    name: str = Field(..., min_length=1, max_length=200, description="任务名称")
    description: str = Field(default="", max_length=1000, description="任务描述")
    cron_expression: str = Field(..., description="Cron表达式，如: */5 * * * *")


class TaskUpdate(BaseModel):
    """更新任务请求"""

    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=1000)
    cron_expression: str | None = Field(default=None)


class TaskResponse(BaseModel):
    """任务响应"""

    id: UUID
    name: str
    description: str
    cron_expression: str
    status: TaskStatus
    locked_by: str | None = None
    locked_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class TaskListResponse(BaseModel):
    """任务列表响应"""

    items: list[TaskResponse]
    total: int
    offset: int
    limit: int


# ── TaskExecution Schemas ─────────────────────────────────


class ExecutionResponse(BaseModel):
    """执行记录响应"""

    id: UUID
    task_id: UUID
    node_id: str
    status: ExecutionStatus
    started_at: datetime | None = None
    finished_at: datetime | None = None
    result: str = ""
    error_message: str = ""


class ExecutionListResponse(BaseModel):
    """执行记录列表响应"""

    items: list[ExecutionResponse]
    total: int


# ── Node Schemas ──────────────────────────────────────────


class NodeHeartbeat(BaseModel):
    """节点心跳请求"""

    node_id: str = Field(..., description="节点标识")
    ip_address: str = Field(default="", description="节点IP")


class NodeResponse(BaseModel):
    """节点响应"""

    id: str
    ip_address: str
    status: NodeStatus
    last_heartbeat: datetime


# ── Common Schemas ────────────────────────────────────────


class TodayExecutionItem(BaseModel):
    """今日执行记录项（含任务名称）"""

    id: UUID
    task_id: UUID
    task_name: str
    node_id: str
    status: ExecutionStatus
    started_at: datetime | None = None
    finished_at: datetime | None = None
    duration_seconds: float | None = None
    result: str = ""
    error_message: str = ""


class TodayExecutionListResponse(BaseModel):
    """今日执行记录列表"""

    items: list[TodayExecutionItem]
    total: int
    success_count: int = 0
    failed_count: int = 0
    running_count: int = 0


# ── Common Schemas ────────────────────────────────────────


class MessageResponse(BaseModel):
    """通用消息响应"""

    message: str
