"""API 集成测试 - 针对 FastAPI 接口"""
import sys
from pathlib import Path

import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport

sys.path.insert(0, str(Path(__file__).parent.parent))

# 重置全局单例，确保测试隔离
import api.tasks as api_module
api_module._repo_instance = None
api_module._scheduler_instance = None
api_module._task_service_instance = None

# 重置 main 模块的全局单例
import main as main_module
main_module._lock_manager = None


@pytest_asyncio.fixture
async def client(tmp_path):
    """创建测试用 HTTP 客户端"""
    import os
    os.environ["JSON_STORAGE_PATH"] = str(tmp_path / "test_tasks.json")

    # 重新初始化 settings 和仓储
    from config import settings
    settings.json_storage_path = str(tmp_path / "test_tasks.json")

    # 重新导入以获取新的 app 实例
    api_module._repo_instance = None
    api_module._scheduler_instance = None
    api_module._task_service_instance = None
    main_module._lock_manager = None

    from main import app
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


@pytest.mark.asyncio
async def test_create_task(client):
    """测试创建任务接口"""
    resp = await client.post("/api/v1/tasks", json={
        "name": "API测试任务",
        "description": "通过API创建",
        "cron_expression": "*/5 * * * *",
    })
    assert resp.status_code == 201
    data = resp.json()
    assert data["name"] == "API测试任务"
    assert data["status"] == "active"


@pytest.mark.asyncio
async def test_list_tasks(client):
    """测试任务列表接口"""
    # 先创建几个任务
    for i in range(3):
        await client.post("/api/v1/tasks", json={
            "name": f"任务{i}",
            "cron_expression": f"*/{i+1} * * * *",
        })

    resp = await client.get("/api/v1/tasks")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] >= 3


@pytest.mark.asyncio
async def test_get_task(client):
    """测试获取任务详情"""
    create_resp = await client.post("/api/v1/tasks", json={
        "name": "详情测试",
        "cron_expression": "* * * * *",
    })
    task_id = create_resp.json()["id"]

    resp = await client.get(f"/api/v1/tasks/{task_id}")
    assert resp.status_code == 200
    assert resp.json()["name"] == "详情测试"


@pytest.mark.asyncio
async def test_get_task_not_found(client):
    """测试获取不存在的任务"""
    resp = await client.get("/api/v1/tasks/00000000-0000-0000-0000-000000000000")
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_update_task(client):
    """测试更新任务"""
    create_resp = await client.post("/api/v1/tasks", json={
        "name": "更新前",
        "cron_expression": "* * * * *",
    })
    task_id = create_resp.json()["id"]

    resp = await client.put(f"/api/v1/tasks/{task_id}", json={"name": "更新后"})
    assert resp.status_code == 200
    assert resp.json()["name"] == "更新后"


@pytest.mark.asyncio
async def test_pause_and_resume_task(client):
    """测试暂停和恢复"""
    create_resp = await client.post("/api/v1/tasks", json={
        "name": "暂停恢复测试",
        "cron_expression": "* * * * *",
    })
    task_id = create_resp.json()["id"]

    # 暂停
    pause_resp = await client.post(f"/api/v1/tasks/{task_id}/pause")
    assert pause_resp.status_code == 200
    assert pause_resp.json()["status"] == "paused"

    # 恢复
    resume_resp = await client.post(f"/api/v1/tasks/{task_id}/resume")
    assert resume_resp.status_code == 200
    assert resume_resp.json()["status"] == "active"


@pytest.mark.asyncio
async def test_trigger_task(client):
    """测试手动触发"""
    create_resp = await client.post("/api/v1/tasks", json={
        "name": "触发测试",
        "cron_expression": "0 0 31 2 *",
    })
    task_id = create_resp.json()["id"]

    resp = await client.post(f"/api/v1/tasks/{task_id}/trigger")
    assert resp.status_code == 200
    assert "triggered" in resp.json()["message"]


@pytest.mark.asyncio
async def test_delete_task(client):
    """测试删除任务"""
    create_resp = await client.post("/api/v1/tasks", json={
        "name": "待删除",
        "cron_expression": "* * * * *",
    })
    task_id = create_resp.json()["id"]

    resp = await client.delete(f"/api/v1/tasks/{task_id}")
    assert resp.status_code == 200

    # 确认已删除
    get_resp = await client.get(f"/api/v1/tasks/{task_id}")
    assert get_resp.status_code == 404


@pytest.mark.asyncio
async def test_task_executions(client):
    """测试执行记录查询"""
    create_resp = await client.post("/api/v1/tasks", json={
        "name": "执行记录测试",
        "cron_expression": "* * * * *",
    })
    task_id = create_resp.json()["id"]

    # 触发一次执行
    await client.post(f"/api/v1/tasks/{task_id}/trigger")

    resp = await client.get(f"/api/v1/tasks/{task_id}/executions")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] >= 1


@pytest.mark.asyncio
async def test_list_tasks_with_filter(client):
    """测试状态筛选"""
    await client.post("/api/v1/tasks", json={
        "name": "筛选测试",
        "cron_expression": "* * * * *",
    })

    resp = await client.get("/api/v1/tasks?status=active")
    assert resp.status_code == 200
    assert all(t["status"] == "active" for t in resp.json()["items"])
