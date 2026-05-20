"""仓储层测试 - 针对 JsonRepository"""
import pytest
from datetime import datetime, timedelta

from models.enums import ExecutionStatus, NodeStatus, TaskStatus
from models.task import Node, Task, TaskExecution


@pytest.mark.asyncio
async def test_create_and_get_task(json_repo, sample_task):
    """测试创建和获取任务"""
    created = await json_repo.create_task(sample_task)
    assert created.id == sample_task.id
    assert created.name == "测试任务"

    fetched = await json_repo.get_task(sample_task.id)
    assert fetched is not None
    assert fetched.name == "测试任务"
    assert fetched.cron_expression == "*/5 * * * *"


@pytest.mark.asyncio
async def test_get_task_not_found(json_repo):
    """测试获取不存在的任务"""
    from uuid import uuid4
    result = await json_repo.get_task(uuid4())
    assert result is None


@pytest.mark.asyncio
async def test_list_tasks(json_repo):
    """测试任务列表"""
    for i in range(3):
        task = Task(name=f"任务{i}", cron_expression=f"*/{i+1} * * * *")
        await json_repo.create_task(task)

    all_tasks = await json_repo.list_tasks()
    assert len(all_tasks) == 3

    count = await json_repo.count_tasks()
    assert count == 3


@pytest.mark.asyncio
async def test_list_tasks_with_status_filter(json_repo):
    """测试按状态筛选任务"""
    t1 = Task(name="活跃任务", cron_expression="* * * * *", status=TaskStatus.ACTIVE)
    t2 = Task(name="暂停任务", cron_expression="* * * * *", status=TaskStatus.PAUSED)
    await json_repo.create_task(t1)
    await json_repo.create_task(t2)

    active_tasks = await json_repo.list_tasks(status=TaskStatus.ACTIVE)
    assert len(active_tasks) == 1
    assert active_tasks[0].name == "活跃任务"

    active_count = await json_repo.count_tasks(status=TaskStatus.ACTIVE)
    assert active_count == 1


@pytest.mark.asyncio
async def test_update_task(json_repo, sample_task):
    """测试更新任务"""
    await json_repo.create_task(sample_task)
    sample_task.name = "更新后的任务"
    sample_task.updated_at = datetime.now()

    updated = await json_repo.update_task(sample_task)
    assert updated.name == "更新后的任务"

    fetched = await json_repo.get_task(sample_task.id)
    assert fetched.name == "更新后的任务"


@pytest.mark.asyncio
async def test_delete_task(json_repo, sample_task):
    """测试删除任务"""
    await json_repo.create_task(sample_task)
    result = await json_repo.delete_task(sample_task.id)
    assert result is True

    fetched = await json_repo.get_task(sample_task.id)
    assert fetched is None


@pytest.mark.asyncio
async def test_delete_task_not_found(json_repo):
    """测试删除不存在的任务"""
    from uuid import uuid4
    result = await json_repo.delete_task(uuid4())
    assert result is False


# ── Execution 测试 ────────────────────────────────────────


@pytest.mark.asyncio
async def test_create_and_get_execution(json_repo, sample_execution):
    """测试创建和获取执行记录"""
    # 需要先创建任务（因为执行记录关联任务）
    task = Task(name="测试任务", cron_expression="* * * * *")
    await json_repo.create_task(task)

    execution = TaskExecution(task_id=task.id, node_id="test-node", status=ExecutionStatus.RUNNING)
    created = await json_repo.create_execution(execution)
    assert created.id == execution.id

    fetched = await json_repo.get_execution(execution.id)
    assert fetched is not None
    assert fetched.node_id == "test-node"


@pytest.mark.asyncio
async def test_list_executions_by_task(json_repo):
    """测试按任务查询执行记录"""
    task1 = Task(name="任务1", cron_expression="* * * * *")
    task2 = Task(name="任务2", cron_expression="* * * * *")
    await json_repo.create_task(task1)
    await json_repo.create_task(task2)

    for i in range(3):
        await json_repo.create_execution(
            TaskExecution(task_id=task1.id, node_id="node-1", status=ExecutionStatus.SUCCESS)
        )
    await json_repo.create_execution(
        TaskExecution(task_id=task2.id, node_id="node-1", status=ExecutionStatus.SUCCESS)
    )

    execs = await json_repo.list_executions(task_id=task1.id)
    assert len(execs) == 3

    all_execs = await json_repo.list_executions()
    assert len(all_execs) == 4


@pytest.mark.asyncio
async def test_update_execution(json_repo):
    """测试更新执行记录"""
    task = Task(name="测试任务", cron_expression="* * * * *")
    await json_repo.create_task(task)

    execution = TaskExecution(task_id=task.id, node_id="test-node", status=ExecutionStatus.RUNNING)
    await json_repo.create_execution(execution)

    execution.status = ExecutionStatus.SUCCESS
    execution.result = "执行成功"
    updated = await json_repo.update_execution(execution)
    assert updated.status == ExecutionStatus.SUCCESS


# ── Node 测试 ─────────────────────────────────────────────


@pytest.mark.asyncio
async def test_upsert_and_get_node(json_repo, sample_node):
    """测试创建和获取节点"""
    await json_repo.upsert_node(sample_node)
    fetched = await json_repo.get_node("test-node")
    assert fetched is not None
    assert fetched.ip_address == "127.0.0.1"


@pytest.mark.asyncio
async def test_upsert_node_update(json_repo, sample_node):
    """测试更新节点（upsert）"""
    await json_repo.upsert_node(sample_node)
    sample_node.ip_address = "192.168.1.1"
    await json_repo.upsert_node(sample_node)

    fetched = await json_repo.get_node("test-node")
    assert fetched.ip_address == "192.168.1.1"


@pytest.mark.asyncio
async def test_list_nodes(json_repo):
    """测试节点列表"""
    await json_repo.upsert_node(Node(id="node-1", ip_address="10.0.0.1"))
    await json_repo.upsert_node(Node(id="node-2", ip_address="10.0.0.2"))
    nodes = await json_repo.list_nodes()
    assert len(nodes) == 2


@pytest.mark.asyncio
async def test_update_offline_nodes(json_repo):
    """测试标记离线节点"""
    # 在线节点（最近心跳）
    await json_repo.upsert_node(Node(id="node-online", ip_address="10.0.0.1", status=NodeStatus.ONLINE))
    # 离线节点（心跳超时 - 手动设置超旧的心跳时间）
    offline_node = Node(
        id="node-offline",
        ip_address="10.0.0.2",
        status=NodeStatus.ONLINE,
        last_heartbeat=datetime.now() - timedelta(seconds=60),
    )
    await json_repo.upsert_node(offline_node)

    count = await json_repo.update_offline_nodes(timeout_seconds=30)
    assert count >= 1

    nodes = await json_repo.list_nodes()
    offline = [n for n in nodes if n.id == "node-offline"]
    assert offline[0].status == NodeStatus.OFFLINE


# ── 分布式锁测试 ──────────────────────────────────────────


@pytest.mark.asyncio
async def test_try_lock_task(json_repo, sample_task):
    """测试任务锁定"""
    await json_repo.create_task(sample_task)

    locked = await json_repo.try_lock_task(sample_task.id, "node-1")
    assert locked is True

    # 再次锁定应该失败
    locked_again = await json_repo.try_lock_task(sample_task.id, "node-2")
    assert locked_again is False


@pytest.mark.asyncio
async def test_unlock_task(json_repo, sample_task):
    """测试释放任务锁"""
    await json_repo.create_task(sample_task)
    await json_repo.try_lock_task(sample_task.id, "node-1")

    # 其他节点不能释放
    unlocked = await json_repo.unlock_task(sample_task.id, "node-2")
    assert unlocked is False

    # 锁持有者可以释放
    unlocked = await json_repo.unlock_task(sample_task.id, "node-1")
    assert unlocked is True


@pytest.mark.asyncio
async def test_release_dead_locks(json_repo):
    """测试死锁恢复"""
    task = Task(name="死锁任务", cron_expression="* * * * *")
    await json_repo.create_task(task)

    # 模拟锁定（手动设置旧的锁定时间）
    await json_repo.try_lock_task(task.id, "dead-node")
    # 直接修改数据模拟超时
    for t in json_repo._data["tasks"]:
        if t["id"] == str(task.id):
            t["locked_at"] = (datetime.now() - timedelta(seconds=60)).isoformat()

    count = await json_repo.release_dead_locks(timeout_seconds=30)
    assert count == 1

    fetched = await json_repo.get_task(task.id)
    assert fetched.locked_by is None
