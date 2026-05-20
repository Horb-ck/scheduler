# 任务调度系统测试报告

**项目名称**: 分布式任务调度系统 (Scheduler)
**测试日期**: 2026-05-16
**测试环境**: Ubuntu 22.04 / Python 3.12.13 / PostgreSQL 14.22
**测试人员**: 自动化测试 + 手动集成测试

---

## 一、测试概览

| 测试类别 | 用例数 | 通过 | 失败 | 通过率 |
|----------|--------|------|------|--------|
| 仓储层单元测试 | 17 | 17 | 0 | 100% |
| 服务层单元测试 | 10 | 10 | 0 | 100% |
| API 集成测试 | 10 | 10 | 0 | 100% |
| 分布式手动测试 | 4 | 4 | 0 | 100% |
| **合计** | **41** | **41** | **0** | **100%** |

---

## 二、自动化测试详情

### 2.1 仓储层测试 (test_repository.py)

测试对象: `JsonRepository` (JSON 文件存储实现)
运行命令: `uv run pytest tests/test_repository.py -v`

| # | 用例名 | 测试内容 | 结果 |
|---|--------|----------|------|
| 1 | test_create_and_get_task | 创建任务并按 ID 查询 | PASSED |
| 2 | test_get_task_not_found | 查询不存在的任务返回 None | PASSED |
| 3 | test_list_tasks | 创建3个任务后列表返回3条 | PASSED |
| 4 | test_list_tasks_with_status_filter | 按状态筛选（active/paused） | PASSED |
| 5 | test_update_task | 更新任务名称后重新查询验证 | PASSED |
| 6 | test_delete_task | 删除后查询返回 None | PASSED |
| 7 | test_delete_task_not_found | 删除不存在的任务返回 False | PASSED |
| 8 | test_create_and_get_execution | 创建执行记录并查询 | PASSED |
| 9 | test_list_executions_by_task | 按任务 ID 筛选执行记录 | PASSED |
| 10 | test_update_execution | 更新执行记录状态和结果 | PASSED |
| 11 | test_upsert_and_get_node | 创建节点并查询 | PASSED |
| 12 | test_upsert_node_update | Upsert 更新节点 IP | PASSED |
| 13 | test_list_nodes | 节点列表查询 | PASSED |
| 14 | test_update_offline_nodes | 心跳超时节点标记为 offline | PASSED |
| 15 | test_try_lock_task | 首次锁定成功，重复锁定失败 | PASSED |
| 16 | test_unlock_task | 锁持有者可释放，非持有者不可释放 | PASSED |
| 17 | test_release_dead_locks | 超时锁自动释放 | PASSED |

### 2.2 服务层测试 (test_task_service.py)

测试对象: `TaskService` (业务逻辑层)
运行命令: `uv run pytest tests/test_task_service.py -v`

| # | 用例名 | 测试内容 | 结果 |
|---|--------|----------|------|
| 1 | test_create_task | 创建任务 + 入库验证 + 调度器注册 | PASSED |
| 2 | test_list_tasks | 创建3个任务后列表总数=3 | PASSED |
| 3 | test_update_task | 更新任务名称 | PASSED |
| 4 | test_delete_task | 删除任务后查询为空 | PASSED |
| 5 | test_pause_and_resume_task | 暂停后状态=paused，恢复后=active | PASSED |
| 6 | test_pause_already_paused_task | 重复暂停抛出 ValueError | PASSED |
| 7 | test_resume_not_paused_task | 恢复非暂停任务抛出 ValueError | PASSED |
| 8 | test_trigger_task | 手动触发产生执行记录，状态为 success | PASSED |
| 9 | test_get_task_not_found | 查询不存在任务返回 None | PASSED |
| 10 | test_update_task_not_found | 更新不存在任务抛出 ValueError | PASSED |

### 2.3 API 集成测试 (test_task_api.py)

测试对象: FastAPI REST 接口 (通过 httpx AsyncClient)
运行命令: `uv run pytest tests/test_task_api.py -v`

| # | 用例名 | HTTP 方法 | 路径 | 结果 |
|---|--------|-----------|------|------|
| 1 | test_create_task | POST | /api/v1/tasks | PASSED |
| 2 | test_list_tasks | GET | /api/v1/tasks | PASSED |
| 3 | test_get_task | GET | /api/v1/tasks/{id} | PASSED |
| 4 | test_get_task_not_found | GET | /api/v1/tasks/{不存在ID} | PASSED (404) |
| 5 | test_update_task | PUT | /api/v1/tasks/{id} | PASSED |
| 6 | test_pause_and_resume_task | POST | /api/v1/tasks/{id}/pause, /resume | PASSED |
| 7 | test_trigger_task | POST | /api/v1/tasks/{id}/trigger | PASSED |
| 8 | test_delete_task | DELETE | /api/v1/tasks/{id} | PASSED |
| 9 | test_task_executions | GET | /api/v1/tasks/{id}/executions | PASSED |
| 10 | test_list_tasks_with_filter | GET | /api/v1/tasks?status=active | PASSED |

---

## 三、分布式手动测试

### 3.1 测试环境

| 项目 | 值 |
|------|-----|
| 存储后端 | PostgreSQL 14.22 |
| 数据库名 | scheduler |
| 节点 A | node-a, 端口 8000, `STORAGE_BACKEND=postgresql NODE_ID=node-a` |
| 节点 B | node-b, 端口 8001, `STORAGE_BACKEND=postgresql NODE_ID=node-b` |
| 心跳超时 | 30 秒 |

### 3.2 测试用例

#### 测试1: 双节点启动与数据加载

**操作**: 分别启动 node-a 和 node-b
**预期**: 两个节点均能连接 PostgreSQL，加载活跃任务到调度器

**实际结果**:
- node-a 日志: `Loaded 2 active tasks into scheduler` + `Application started (node: node-a, backend: postgresql)`
- node-b 日志: `Loaded 2 active tasks into scheduler` + `Application started (node: node-b, backend: postgresql)`

**结论**: PASSED

#### 测试2: 节点心跳与状态同步

**操作**: 两个节点运行一段时间后查询节点列表
**预期**: node-a 和 node-b 均显示 online

**实际结果**:
```json
[
  {"id":"node-b","status":"online","last_heartbeat":"2026-05-16T07:58:55Z"},
  {"id":"node-a","status":"online","last_heartbeat":"2026-05-16T07:58:51Z"},
  {"id":"node-1","status":"offline",...},  // 旧测试数据自动标记离线
  {"id":"node-2","status":"offline",...},
  {"id":"node-3","status":"offline",...}
]
```

**结论**: PASSED - 心跳机制正常，离线节点自动标记

#### 测试3: 防重复执行（核心功能）

**操作**: 同时向两个节点发送同一任务的触发请求
```bash
curl -X POST http://localhost:8000/api/v1/tasks/{task_id}/trigger &
curl -X POST http://localhost:8001/api/v1/tasks/{task_id}/trigger &
wait
```

**预期**: 只有 1 个节点成功执行，另一个节点跳过

**实际结果**:
- 执行记录仅产生 1 条 (node_id: "node-a")
- node-b 日志: `Task a0eebc99-... already locked by another node, skipping`

**结论**: PASSED - PostgreSQL 行锁原子操作生效，同一任务不会被重复执行

#### 测试4: 反向抢锁验证

**操作**: 先向 node-b 触发任务，同时向 node-a 也触发
**预期**: 只有一个节点执行成功

**实际结果**: 仍然只产生 1 条执行记录，抢锁方向不影响正确性

**结论**: PASSED

---

## 四、HTML 看板功能验证

| 功能 | 验证方式 | 结果 |
|------|----------|------|
| 看板页面加载 | GET / 返回 200 | PASSED |
| 任务列表展示 | 页面显示数据库中的任务 | PASSED |
| 创建任务（定闹钟 UI） | 选择频率/时间后提交 | PASSED |
| 暂停/恢复任务 | 点击按钮状态切换 | PASSED |
| 手动触发 | 触发后产生执行记录 | PASSED |
| 删除任务 | 确认弹窗后删除 | PASSED |
| 执行记录查看 | 点击"记录"按钮展示 | PASSED |
| 统计卡片 | 总数/活跃/暂停/今日执行 | PASSED |
| 节点状态显示 | 顶部显示在线节点数 | PASSED |
| Cron 中文描述 | "每天 09:00" 等可读格式 | PASSED |
| 10秒自动刷新 | 页面自动更新数据 | PASSED |
| OpenAPI 文档 | GET /docs 返回 200 | PASSED |

---

## 五、已知限制

1. **JSON 模式不支持分布式**: JsonRepository 使用内存锁，仅适用于单节点开发环境
2. **任务执行为 print 模拟**: 当前 `_execute_task` 仅打印日志，未对接真实任务执行器
3. **执行记录总数查询**: `get_executions` 中 count 查询采用 `list_executions(limit=999999)` 方式，大数据量下需优化
4. **看板无认证**: 当前 API 和看板均无鉴权机制，生产环境需增加

---

## 六、测试结论

系统在以下方面功能正常：

- 任务 CRUD 全流程（创建/查询/更新/删除）
- 任务暂停与恢复机制
- 定时调度引擎（APScheduler 集成）
- 数据层工厂模式（JSON/PostgreSQL 双后端切换）
- PostgreSQL 分布式防重复执行（行锁原子操作）
- 节点心跳与离线检测
- 死锁自动恢复
- HTML 看板完整功能

系统已具备单节点完整功能和分布式基本能力，可进入下一阶段开发（真实任务执行器、鉴权、监控等）。
