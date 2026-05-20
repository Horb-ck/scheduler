-- 任务调度系统 PostgreSQL Schema
-- 创建数据库: CREATE DATABASE scheduler;

-- 任务表
CREATE TABLE IF NOT EXISTS tasks (
    id              UUID PRIMARY KEY,
    name            VARCHAR(200) NOT NULL,
    description     TEXT DEFAULT '',
    cron_expression VARCHAR(100) NOT NULL,
    status          VARCHAR(20) NOT NULL DEFAULT 'active'
                        CHECK (status IN ('active', 'paused', 'deleted')),
    locked_by       VARCHAR(100),
    locked_at       TIMESTAMP WITH TIME ZONE,
    created_at      TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
);

-- 任务执行记录表
CREATE TABLE IF NOT EXISTS task_executions (
    id              UUID PRIMARY KEY,
    task_id         UUID NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,
    node_id         VARCHAR(100) NOT NULL,
    status          VARCHAR(20) NOT NULL DEFAULT 'pending'
                        CHECK (status IN ('pending', 'running', 'success', 'failed')),
    started_at      TIMESTAMP WITH TIME ZONE,
    finished_at     TIMESTAMP WITH TIME ZONE,
    result          TEXT DEFAULT '',
    error_message   TEXT DEFAULT ''
);

-- 节点表
CREATE TABLE IF NOT EXISTS nodes (
    id              VARCHAR(100) PRIMARY KEY,
    ip_address      VARCHAR(50) DEFAULT '',
    status          VARCHAR(20) NOT NULL DEFAULT 'online'
                        CHECK (status IN ('online', 'offline')),
    last_heartbeat  TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
);

-- 索引
CREATE INDEX IF NOT EXISTS idx_tasks_status ON tasks(status);
CREATE INDEX IF NOT EXISTS idx_tasks_locked_by ON tasks(locked_by) WHERE locked_by IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_executions_task_id ON task_executions(task_id);
CREATE INDEX IF NOT EXISTS idx_executions_status ON task_executions(status);
CREATE INDEX IF NOT EXISTS idx_executions_started_at ON task_executions(started_at DESC);
CREATE INDEX IF NOT EXISTS idx_nodes_status ON nodes(status);

-- updated_at 自动更新触发器
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS set_updated_at ON tasks;
CREATE TRIGGER set_updated_at
    BEFORE UPDATE ON tasks
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();
