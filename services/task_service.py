import logging
from datetime import datetime
from uuid import UUID

from models.enums import ExecutionStatus, TaskStatus
from models.task import Task
from repositories.base import BaseRepository
from schemas.task import TaskCreate, TaskUpdate
from services.scheduler_service import SchedulerService

logger = logging.getLogger(__name__)


class TaskService:
    """任务业务逻辑服务"""

    def __init__(self, repository: BaseRepository, scheduler_service: SchedulerService):
        self._repo = repository
        self._scheduler = scheduler_service

    async def create_task(self, data: TaskCreate) -> Task:
        """创建任务并注册到调度器"""
        task = Task(
            name=data.name,
            description=data.description,
            cron_expression=data.cron_expression,
        )
        task = await self._repo.create_task(task)
        self._scheduler.add_task(task.id, task.cron_expression)
        logger.info("Created task: %s (%s)", task.name, task.id)
        return task

    async def get_task(self, task_id: UUID) -> Task | None:
        """获取任务详情"""
        return await self._repo.get_task(task_id)

    async def list_tasks(
        self, status: TaskStatus | None = None, offset: int = 0, limit: int = 100
    ) -> tuple[list[Task], int]:
        """获取任务列表和总数"""
        tasks = await self._repo.list_tasks(status=status, offset=offset, limit=limit)
        total = await self._repo.count_tasks(status=status)
        return tasks, total

    async def update_task(self, task_id: UUID, data: TaskUpdate) -> Task:
        """更新任务"""
        task = await self._repo.get_task(task_id)
        if not task:
            raise ValueError(f"Task {task_id} not found")

        if data.name is not None:
            task.name = data.name
        if data.description is not None:
            task.description = data.description
        if data.cron_expression is not None:
            task.cron_expression = data.cron_expression

        task.updated_at = datetime.now()
        task = await self._repo.update_task(task)

        # 如果任务处于活跃状态，更新调度器
        if task.status == TaskStatus.ACTIVE:
            self._scheduler.update_task(task.id, task.cron_expression)

        logger.info("Updated task: %s (%s)", task.name, task.id)
        return task

    async def delete_task(self, task_id: UUID) -> bool:
        """删除任务"""
        task = await self._repo.get_task(task_id)
        if not task:
            return False

        self._scheduler.remove_task(task_id)
        result = await self._repo.delete_task(task_id)
        if result:
            logger.info("Deleted task: %s (%s)", task.name, task_id)
        return result

    async def pause_task(self, task_id: UUID) -> Task:
        """暂停任务"""
        task = await self._repo.get_task(task_id)
        if not task:
            raise ValueError(f"Task {task_id} not found")
        if task.status == TaskStatus.PAUSED:
            raise ValueError(f"Task {task_id} is already paused")

        task.status = TaskStatus.PAUSED
        task.updated_at = datetime.now()
        task = await self._repo.update_task(task)
        self._scheduler.pause_task(task_id)

        logger.info("Paused task: %s (%s)", task.name, task.id)
        return task

    async def resume_task(self, task_id: UUID) -> Task:
        """恢复任务"""
        task = await self._repo.get_task(task_id)
        if not task:
            raise ValueError(f"Task {task_id} not found")
        if task.status != TaskStatus.PAUSED:
            raise ValueError(f"Task {task_id} is not paused")

        task.status = TaskStatus.ACTIVE
        task.updated_at = datetime.now()
        task = await self._repo.update_task(task)
        self._scheduler.resume_task(task_id, task.cron_expression)

        logger.info("Resumed task: %s (%s)", task.name, task.id)
        return task

    async def trigger_task(self, task_id: UUID) -> None:
        """手动触发任务"""
        task = await self._repo.get_task(task_id)
        if not task:
            raise ValueError(f"Task {task_id} not found")

        logger.info("Manually triggering task: %s (%s)", task.name, task_id)
        await self._scheduler.trigger_task(task_id)

    async def get_executions(self, task_id: UUID, offset: int = 0, limit: int = 100) -> tuple[list, int]:
        """获取任务执行记录"""
        executions = await self._repo.list_executions(task_id=task_id, offset=offset, limit=limit)
        total = await self._repo.count_executions(task_id=task_id)
        return executions, total
