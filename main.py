import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import FileResponse

from api.tasks import get_repository, get_scheduler_service, router
from config import settings
from distributed.lock import DistributedLockManager
from repositories.base import BaseRepository

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)

_lock_manager: DistributedLockManager | None = None


def get_lock_manager(repo: BaseRepository | None = None) -> DistributedLockManager:
    global _lock_manager
    if _lock_manager is None:
        if repo is None:
            repo = get_repository()
        _lock_manager = DistributedLockManager(repo)
    return _lock_manager


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    # 启动
    repo = get_repository()
    scheduler = get_scheduler_service(repo)
    lock_mgr = get_lock_manager(repo)
    scheduler.start()
    await scheduler.load_active_tasks()
    await lock_mgr.start()
    logging.info("Application started (node: %s, backend: %s)", settings.node_id, settings.storage_backend)

    yield

    # 关闭
    await lock_mgr.stop()
    scheduler.shutdown()
    logging.info("Application shutdown")


app = FastAPI(
    title=settings.app_name,
    description="分布式任务调度系统 - 支持定时任务创建、暂停/恢复、多节点防重复执行",
    version="0.1.0",
    lifespan=lifespan,
)

# 注册 API 路由
app.include_router(router)


# ── HTML 看板页面 ─────────────────────────────────────────


@app.get("/", include_in_schema=False)
async def dashboard():
    """返回 HTML 看板页面"""
    return FileResponse("static/index.html")
