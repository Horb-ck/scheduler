from datetime import datetime, timezone
from uuid import UUID
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Query

from config import settings
from models.enums import ExecutionStatus, TaskStatus
from models.task import Node
from repositories.base import BaseRepository
from repositories import create_repository
from schemas.task import (
    ExecutionListResponse,
    ExecutionResponse,
    MessageResponse,
    NodeHeartbeat,
    NodeResponse,
    TaskCreate,
    TaskListResponse,
    TaskResponse,
    TaskUpdate,
    TodayExecutionItem,
    TodayExecutionListResponse,
)
from services.scheduler_service import SchedulerService
from services.task_service import TaskService

router = APIRouter(prefix="/api/v1", tags=["tasks"])

# ── 依赖注入 ──────────────────────────────────────────────

_repo_instance: BaseRepository | None = None
_scheduler_instance: SchedulerService | None = None
_task_service_instance: TaskService | None = None


def get_repository() -> BaseRepository:
    global _repo_instance
    if _repo_instance is None:
        _repo_instance = create_repository()
    return _repo_instance


def get_scheduler_service(repo: BaseRepository = Depends(get_repository)) -> SchedulerService:
    global _scheduler_instance
    if _scheduler_instance is None:
        _scheduler_instance = SchedulerService(repo)
    return _scheduler_instance


def get_task_service(
    repo: BaseRepository = Depends(get_repository),
    scheduler: SchedulerService = Depends(get_scheduler_service),
) -> TaskService:
    global _task_service_instance
    if _task_service_instance is None:
        _task_service_instance = TaskService(repo, scheduler)
    return _task_service_instance


# ── Task 接口 ─────────────────────────────────────────────


@router.post("/tasks", response_model=TaskResponse, status_code=201)
async def create_task(data: TaskCreate, service: TaskService = Depends(get_task_service)):
    """创建定时任务"""
    task = await service.create_task(data)
    return TaskResponse.model_validate(task.model_dump())


@router.get("/tasks", response_model=TaskListResponse)
async def list_tasks(
    status: TaskStatus | None = Query(default=None, description="按状态筛选"),
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=500),
    service: TaskService = Depends(get_task_service),
):
    """获取任务列表"""
    tasks, total = await service.list_tasks(status=status, offset=offset, limit=limit)
    return TaskListResponse(
        items=[TaskResponse.model_validate(t.model_dump()) for t in tasks],
        total=total,
        offset=offset,
        limit=limit,
    )


@router.get("/tasks/{task_id}", response_model=TaskResponse)
async def get_task(task_id: UUID, service: TaskService = Depends(get_task_service)):
    """获取任务详情"""
    task = await service.get_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    return TaskResponse.model_validate(task.model_dump())


@router.put("/tasks/{task_id}", response_model=TaskResponse)
async def update_task(
    task_id: UUID, data: TaskUpdate, service: TaskService = Depends(get_task_service)
):
    """更新任务"""
    try:
        task = await service.update_task(task_id, data)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    return TaskResponse.model_validate(task.model_dump())


@router.delete("/tasks/{task_id}", response_model=MessageResponse)
async def delete_task(task_id: UUID, service: TaskService = Depends(get_task_service)):
    """删除任务"""
    deleted = await service.delete_task(task_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Task not found")
    return MessageResponse(message="Task deleted")


@router.post("/tasks/{task_id}/pause", response_model=TaskResponse)
async def pause_task(task_id: UUID, service: TaskService = Depends(get_task_service)):
    """暂停任务"""
    try:
        task = await service.pause_task(task_id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return TaskResponse.model_validate(task.model_dump())


@router.post("/tasks/{task_id}/resume", response_model=TaskResponse)
async def resume_task(task_id: UUID, service: TaskService = Depends(get_task_service)):
    """恢复任务"""
    try:
        task = await service.resume_task(task_id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return TaskResponse.model_validate(task.model_dump())


@router.post("/tasks/{task_id}/trigger", response_model=MessageResponse)
async def trigger_task(task_id: UUID, service: TaskService = Depends(get_task_service)):
    """手动触发任务"""
    try:
        await service.trigger_task(task_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    return MessageResponse(message="Task triggered")


@router.get("/tasks/{task_id}/executions", response_model=ExecutionListResponse)
async def get_task_executions(
    task_id: UUID,
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=500),
    repo: BaseRepository = Depends(get_repository),
):
    """获取任务执行记录"""
    executions = await repo.list_executions(task_id=task_id, offset=offset, limit=limit)
    total = await repo.count_executions(task_id=task_id)
    return ExecutionListResponse(
        items=[ExecutionResponse.model_validate(e.model_dump()) for e in executions],
        total=total,
    )


# ── 今日执行记录 ──────────────────────────────────────


def _to_shanghai_date(dt: datetime, tz: ZoneInfo) -> str:
    """将 datetime 转为 Asia/Shanghai 时区的日期字符串"""
    if dt.tzinfo is None:
        # naive datetime 视为 Asia/Shanghai 本地时间
        dt = dt.replace(tzinfo=tz)
    else:
        dt = dt.astimezone(tz)
    return dt.date().isoformat()


@router.get("/executions/today", response_model=TodayExecutionListResponse)
async def get_today_executions(repo: BaseRepository = Depends(get_repository)):
    """获取今日执行记录（跨所有任务）"""
    # 使用 Asia/Shanghai 时区获取今日日期
    shanghai_tz = ZoneInfo("Asia/Shanghai")
    today = datetime.now(shanghai_tz).date().isoformat()

    # 获取任务名称映射
    tasks = await repo.list_tasks(limit=1000)
    task_map = {str(t.id): t.name for t in tasks}

    # 获取最近的执行记录并筛选今日
    all_execs = await repo.list_executions(limit=500)
    today_execs = [
        e
        for e in all_execs
        if e.started_at and _to_shanghai_date(e.started_at, shanghai_tz) == today
    ]

    # 构建响应
    items = []
    for e in today_execs:
        duration = None
        if e.started_at and e.finished_at:
            duration = (e.finished_at - e.started_at).total_seconds()
        items.append(
            TodayExecutionItem(
                id=e.id,
                task_id=e.task_id,
                task_name=task_map.get(str(e.task_id), "未知任务"),
                node_id=e.node_id,
                status=e.status,
                started_at=e.started_at,
                finished_at=e.finished_at,
                duration_seconds=duration,
                result=e.result,
                error_message=e.error_message,
            )
        )

    return TodayExecutionListResponse(
        items=items,
        total=len(items),
        success_count=sum(1 for i in items if i.status == ExecutionStatus.SUCCESS),
        failed_count=sum(1 for i in items if i.status == ExecutionStatus.FAILED),
        running_count=sum(1 for i in items if i.status == ExecutionStatus.RUNNING),
    )


# ── Node 接口 ─────────────────────────────────────────────


@router.get("/nodes", response_model=list[NodeResponse])
async def list_nodes(repo: BaseRepository = Depends(get_repository)):
    """获取节点列表"""
    nodes = await repo.list_nodes()
    return [NodeResponse.model_validate(n.model_dump()) for n in nodes]


@router.post("/nodes/heartbeat", response_model=NodeResponse)
async def node_heartbeat(data: NodeHeartbeat, repo: BaseRepository = Depends(get_repository)):
    """节点心跳"""
    node = Node(
        id=data.node_id,
        ip_address=data.ip_address,
        last_heartbeat=datetime.now(),
    )
    node = await repo.upsert_node(node)
    return NodeResponse.model_validate(node.model_dump())
