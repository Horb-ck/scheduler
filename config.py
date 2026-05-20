import os
from pydantic_settings import BaseSettings
from pydantic import Field


class Settings(BaseSettings):
    """应用配置"""

    # 应用配置
    app_name: str = "Task Scheduler"
    debug: bool = Field(default=False, alias="DEBUG")

    # 存储后端类型: json / postgresql
    storage_backend: str = Field(default="json", alias="STORAGE_BACKEND")

    # JSON 存储配置
    json_storage_path: str = Field(default="data/tasks.json", alias="JSON_STORAGE_PATH")

    # PostgreSQL 配置
    pg_host: str = Field(default="localhost", alias="PG_HOST")
    pg_port: int = Field(default=5432, alias="PG_PORT")
    pg_user: str = Field(default="scheduler", alias="PG_USER")
    pg_password: str = Field(default="scheduler", alias="PG_PASSWORD")
    pg_database: str = Field(default="scheduler", alias="PG_DATABASE")

    # 节点配置
    node_id: str = Field(default_factory=lambda: os.getenv("NODE_ID", os.uname().nodename))
    heartbeat_timeout_seconds: int = Field(default=30, alias="HEARTBEAT_TIMEOUT_SECONDS")

    @property
    def pg_dsn(self) -> str:
        return (
            f"postgresql+asyncpg://{self.pg_user}:{self.pg_password}"
            f"@{self.pg_host}:{self.pg_port}/{self.pg_database}"
        )

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8", "populate_by_name": True}


settings = Settings()
