import asyncio
import logging
from datetime import datetime
from uuid import UUID

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from config import settings
from models.enums import ExecutionStatus, TaskStatus
from models.task import TaskExecution
from repositories.base import BaseRepository

logger = logging.getLogger(__name__)


class SchedulerService:
    """调度器核心服务 - 管理 APScheduler 与任务的绑定"""

    def __init__(self, repository: BaseRepository):
        self._repo = repository
        self._scheduler = AsyncIOScheduler(timezone="Asia/Shanghai")
        self._started = False

    @property
    def scheduler(self) -> AsyncIOScheduler:
        return self._scheduler

    def start(self) -> None:
        """启动调度器"""
        if not self._started:
            self._scheduler.start()
            self._started = True
            logger.info("Scheduler started")

    def shutdown(self) -> None:
        """关闭调度器"""
        if self._started:
            self._scheduler.shutdown(wait=False)
            self._started = False
            logger.info("Scheduler stopped")

    async def load_active_tasks(self) -> None:
        """启动时从存储加载所有活跃任务到调度器"""
        tasks = await self._repo.list_tasks(status=TaskStatus.ACTIVE)
        for task in tasks:
            self._add_job(task.id, task.cron_expression)
        logger.info("Loaded %d active tasks into scheduler", len(tasks))

    def _add_job(self, task_id: UUID, cron_expression: str) -> None:
        """添加调度任务"""
        job_id = str(task_id)
        try:
            # 移除已存在的同ID任务，避免重复
            if self._scheduler.get_job(job_id):
                self._scheduler.remove_job(job_id)
            trigger = CronTrigger.from_crontab(cron_expression, timezone="Asia/Shanghai")
            self._scheduler.add_job(
                self._execute_task,
                trigger=trigger,
                id=job_id,
                args=[task_id],
                replace_existing=True,
            )
            logger.info("Added job for task %s with cron: %s", task_id, cron_expression)
        except Exception as e:
            logger.error("Failed to add job for task %s: %s", task_id, e)

    def _remove_job(self, task_id: UUID) -> None:
        """移除调度任务"""
        job_id = str(task_id)
        if self._scheduler.get_job(job_id):
            self._scheduler.remove_job(job_id)
            logger.info("Removed job for task %s", task_id)

    def add_task(self, task_id: UUID, cron_expression: str) -> None:
        """添加任务到调度器"""
        self._add_job(task_id, cron_expression)

    def pause_task(self, task_id: UUID) -> None:
        """暂停调度任务"""
        self._remove_job(task_id)

    def resume_task(self, task_id: UUID, cron_expression: str) -> None:
        """恢复调度任务"""
        self._add_job(task_id, cron_expression)

    def update_task(self, task_id: UUID, cron_expression: str) -> None:
        """更新调度任务的cron表达式"""
        self._add_job(task_id, cron_expression)

    def remove_task(self, task_id: UUID) -> None:
        """移除调度任务"""
        self._remove_job(task_id)

    async def _execute_task(self, task_id: UUID) -> None:
        """执行任务（被调度器调用）"""
        task = await self._repo.get_task(task_id)
        if not task or task.status != TaskStatus.ACTIVE:
            logger.info("Task %s is not active, skipping execution", task_id)
            return

        node_id = settings.node_id

        # 尝试抢占任务（分布式防重复执行）
        locked = await self._repo.try_lock_task(task_id, node_id)
        if not locked:
            logger.info("Task %s already locked by another node, skipping", task_id)
            return

        # 创建执行记录
        execution = TaskExecution(
            task_id=task_id,
            node_id=node_id,
            status=ExecutionStatus.RUNNING,
            started_at=datetime.now(),
        )
        execution = await self._repo.create_execution(execution)

        try:
            # 模拟任务执行（print）
            logger.info("Executing task '%s' (id=%s) on node %s", task.name, task_id, node_id)
            print(f"[{datetime.now().isoformat()}] Executing task: {task.name} (id={task_id}) on node {node_id}")

            # 模拟耗时
            await asyncio.sleep(0.1)

            # 更新执行记录为成功
            execution.status = ExecutionStatus.SUCCESS
            execution.finished_at = datetime.now()
            execution.result = f"Task '{task.name}' executed successfully on node {node_id}"
            await self._repo.update_execution(execution)

            logger.info("Task '%s' executed successfully", task.name)

        except Exception as e:
            # 更新执行记录为失败
            execution.status = ExecutionStatus.FAILED
            execution.finished_at = datetime.now()
            execution.error_message = str(e)
            await self._repo.update_execution(execution)
            logger.error("Task '%s' execution failed: %s", task.name, e)

        finally:
            # 释放任务锁
            await self._repo.unlock_task(task_id, node_id)

    async def trigger_task(self, task_id: UUID) -> None:
        """手动触发任务（立即执行）"""
        await self._execute_task(task_id)
