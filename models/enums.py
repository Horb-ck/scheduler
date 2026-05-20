from enum import Enum


class TaskStatus(str, Enum):
    """任务状态"""

    ACTIVE = "active"
    PAUSED = "paused"
    DELETED = "deleted"


class ExecutionStatus(str, Enum):
    """执行状态"""

    PENDING = "pending"
    RUNNING = "running"
    SUCCESS = "success"
    FAILED = "failed"


class NodeStatus(str, Enum):
    """节点状态"""

    ONLINE = "online"
    OFFLINE = "offline"
