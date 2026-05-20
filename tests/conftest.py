import sys
from pathlib import Path
from uuid import uuid4

import pytest
import pytest_asyncio

# 将项目根目录加入 sys.path
sys.path.insert(0, str(Path(__file__).parent.parent))

from models.enums import ExecutionStatus, TaskStatus
from models.task import Node, Task, TaskExecution
from repositories.json_repository import JsonRepository


@pytest_asyncio.fixture
async def json_repo(tmp_path):
    """创建一个使用临时文件的 JSON 仓储实例"""
    repo = JsonRepository(str(tmp_path / "test_tasks.json"))
    yield repo


@pytest_asyncio.fixture
async def sample_task():
    """创建一个示例任务"""
    return Task(
        name="测试任务",
        description="用于单元测试",
        cron_expression="*/5 * * * *",
    )


@pytest_asyncio.fixture
async def sample_execution(sample_task):
    """创建一个示例执行记录"""
    return TaskExecution(
        task_id=sample_task.id,
        node_id="test-node",
        status=ExecutionStatus.RUNNING,
    )


@pytest_asyncio.fixture
async def sample_node():
    """创建一个示例节点"""
    return Node(
        id="test-node",
        ip_address="127.0.0.1",
    )
