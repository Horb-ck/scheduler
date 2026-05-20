"""服务层测试 - 针对 TaskService"""
import sys
from pathlib import Path

import pytest
import pytest_asyncio

sys.path.insert(0, str(Path(__file__).parent.parent))

from models.enums import TaskStatus
from schemas.task import TaskCreate, TaskUpdate
from services.scheduler_service import SchedulerService
from services.task_service import TaskService
from repositories.json_repository import JsonRepository


@pytest_asyncio.fixture
async def setup(tmp_path):
    """搭建测试环境"""
    repo = JsonRepository(str(tmp_path / "test_tasks.json"))
    scheduler = SchedulerService(repo)
    service = TaskService(repo, scheduler)
    yield repo, scheduler, service


@pytest.mark.asyncio
async def test_create_task(setup):
    """测试创建任务"""
    repo, scheduler, service = setup
    data = TaskCreate(name="测试任务", description="描述", cron_expression="*/5 * * * *")
    task = await service.create_task(data)

    assert task.name == "测试任务"
    assert task.cron_expression == "*/5 * * * *"
    assert task.status == TaskStatus.ACTIVE

    # 验证已入库
    fetched = await repo.get_task(task.id)
    assert fetched is not None


@pytest.mark.asyncio
async def test_list_tasks(setup):
    """测试任务列表"""
    repo, scheduler, service = setup
    for i in range(3):
        await service.create_task(TaskCreate(name=f"任务{i}", cron_expression=f"*/{i+1} * * * *"))

    tasks, total = await service.list_tasks()
    assert total == 3
    assert len(tasks) == 3


@pytest.mark.asyncio
async def test_update_task(setup):
    """测试更新任务"""
    repo, scheduler, service = setup
    task = await service.create_task(TaskCreate(name="原任务", cron_expression="* * * * *"))

    updated = await service.update_task(task.id, TaskUpdate(name="新任务名"))
    assert updated.name == "新任务名"


@pytest.mark.asyncio
async def test_delete_task(setup):
    """测试删除任务"""
    repo, scheduler, service = setup
    task = await service.create_task(TaskCreate(name="待删除", cron_expression="* * * * *"))

    result = await service.delete_task(task.id)
    assert result is True

    fetched = await repo.get_task(task.id)
    assert fetched is None


@pytest.mark.asyncio
async def test_pause_and_resume_task(setup):
    """测试暂停和恢复任务"""
    repo, scheduler, service = setup
    task = await service.create_task(TaskCreate(name="暂停测试", cron_expression="* * * * *"))

    # 暂停
    paused = await service.pause_task(task.id)
    assert paused.status == TaskStatus.PAUSED

    # 恢复
    resumed = await service.resume_task(task.id)
    assert resumed.status == TaskStatus.ACTIVE


@pytest.mark.asyncio
async def test_pause_already_paused_task(setup):
    """测试重复暂停"""
    repo, scheduler, service = setup
    task = await service.create_task(TaskCreate(name="重复暂停", cron_expression="* * * * *"))
    await service.pause_task(task.id)

    with pytest.raises(ValueError, match="already paused"):
        await service.pause_task(task.id)


@pytest.mark.asyncio
async def test_resume_not_paused_task(setup):
    """测试恢复未暂停的任务"""
    repo, scheduler, service = setup
    task = await service.create_task(TaskCreate(name="未暂停", cron_expression="* * * * *"))

    with pytest.raises(ValueError, match="not paused"):
        await service.resume_task(task.id)


@pytest.mark.asyncio
async def test_trigger_task(setup):
    """测试手动触发任务"""
    repo, scheduler, service = setup
    task = await service.create_task(TaskCreate(name="触发测试", cron_expression="0 0 31 2 *"))

    await service.trigger_task(task.id)

    # 验证执行记录
    executions = await repo.list_executions(task_id=task.id)
    assert len(executions) == 1
    assert executions[0].status.value in ("success", "failed")


@pytest.mark.asyncio
async def test_get_task_not_found(setup):
    """测试获取不存在的任务"""
    repo, scheduler, service = setup
    from uuid import uuid4
    result = await service.get_task(uuid4())
    assert result is None


@pytest.mark.asyncio
async def test_update_task_not_found(setup):
    """测试更新不存在的任务"""
    repo, scheduler, service = setup
    from uuid import uuid4
    with pytest.raises(ValueError, match="not found"):
        await service.update_task(uuid4(), TaskUpdate(name="不存在"))
