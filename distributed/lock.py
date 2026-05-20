import asyncio
import logging

from config import settings
from repositories.base import BaseRepository

logger = logging.getLogger(__name__)


class DistributedLockManager:
    """分布式锁管理器

    负责：
    1. 定期发送节点心跳
    2. 定期检测和释放死锁
    3. 定期标记离线节点
    """

    def __init__(self, repository: BaseRepository):
        self._repo = repository
        self._running = False
        self._tasks: list[asyncio.Task] = []

    async def start(self) -> None:
        """启动后台守护任务"""
        if self._running:
            return

        self._running = True
        self._tasks = [
            asyncio.create_task(self._heartbeat_loop(), name="heartbeat"),
            asyncio.create_task(self._deadlock_detection_loop(), name="deadlock_detection"),
            asyncio.create_task(self._node_cleanup_loop(), name="node_cleanup"),
        ]
        logger.info("DistributedLockManager started (node: %s)", settings.node_id)

    async def stop(self) -> None:
        """停止后台守护任务"""
        self._running = False
        for task in self._tasks:
            task.cancel()
        await asyncio.gather(*self._tasks, return_exceptions=True)
        self._tasks.clear()
        logger.info("DistributedLockManager stopped")

    async def _heartbeat_loop(self) -> None:
        """每10秒发送一次心跳"""
        while self._running:
            try:
                from models.task import Node
                from datetime import datetime

                node = Node(
                    id=settings.node_id,
                    ip_address="127.0.0.1",
                    last_heartbeat=datetime.now(),
                )
                await self._repo.upsert_node(node)
            except Exception as e:
                logger.error("Heartbeat failed: %s", e)

            await asyncio.sleep(10)

    async def _deadlock_detection_loop(self) -> None:
        """每30秒检测一次死锁"""
        while self._running:
            try:
                count = await self._repo.release_dead_locks(
                    timeout_seconds=settings.heartbeat_timeout_seconds
                )
                if count > 0:
                    logger.warning("Released %d dead locks", count)
            except Exception as e:
                logger.error("Deadlock detection failed: %s", e)

            await asyncio.sleep(30)

    async def _node_cleanup_loop(self) -> None:
        """每30秒清理一次离线节点"""
        while self._running:
            try:
                count = await self._repo.update_offline_nodes(
                    timeout_seconds=settings.heartbeat_timeout_seconds
                )
                if count > 0:
                    logger.warning("Marked %d nodes as offline", count)
            except Exception as e:
                logger.error("Node cleanup failed: %s", e)

            await asyncio.sleep(30)
