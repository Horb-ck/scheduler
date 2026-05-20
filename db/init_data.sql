-- 测试初始化数据
-- 使用前请先执行 schema.sql 创建表结构

-- 插入测试任务
INSERT INTO tasks (id, name, description, cron_expression, status, created_at, updated_at)
VALUES
    ('a0eebc99-9c0b-4ef8-bb6d-6bb9bd380a11', '每日邮件通知', '每天早上9点发送邮件通知', '0 9 * * *', 'active', NOW(), NOW()),
    ('a0eebc99-9c0b-4ef8-bb6d-6bb9bd380a12', '每小时数据备份', '每小时执行一次数据备份', '0 * * * *', 'active', NOW(), NOW()),
    ('a0eebc99-9c0b-4ef8-bb6d-6bb9bd380a13', '每周报告生成', '每周一早上8点生成周报', '0 8 * * 1', 'paused', NOW(), NOW());

-- 插入测试节点
INSERT INTO nodes (id, ip_address, status, last_heartbeat)
VALUES
    ('node-1', '192.168.1.101', 'online', NOW()),
    ('node-2', '192.168.1.102', 'online', NOW() - INTERVAL '15 seconds'),
    ('node-3', '192.168.1.103', 'offline', NOW() - INTERVAL '60 seconds');

-- 插入测试执行记录
INSERT INTO task_executions (id, task_id, node_id, status, started_at, finished_at, result, error_message)
VALUES
    ('b0eebc99-9c0b-4ef8-bb6d-6bb9bd380b01', 'a0eebc99-9c0b-4ef8-bb6d-6bb9bd380a11', 'node-1', 'success', NOW() - INTERVAL '25 hours', NOW() - INTERVAL '25 hours' + INTERVAL '1 second', 'Task executed successfully', ''),
    ('b0eebc99-9c0b-4ef8-bb6d-6bb9bd380b02', 'a0eebc99-9c0b-4ef8-bb6d-6bb9bd380a11', 'node-1', 'success', NOW() - INTERVAL '1 hour', NOW() - INTERVAL '1 hour' + INTERVAL '1 second', 'Task executed successfully', ''),
    ('b0eebc99-9c0b-4ef8-bb6d-6bb9bd380b03', 'a0eebc99-9c0b-4ef8-bb6d-6bb9bd380a12', 'node-2', 'failed', NOW() - INTERVAL '30 minutes', NOW() - INTERVAL '30 minutes' + INTERVAL '5 seconds', '', 'Connection timeout');
