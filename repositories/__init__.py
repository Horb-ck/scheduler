from config import settings
from repositories.base import BaseRepository
from repositories.json_repository import JsonRepository
from repositories.pg_repository import PgRepository


def create_repository() -> BaseRepository:
    """仓储工厂：根据配置创建对应的仓储实例"""
    if settings.storage_backend == "postgresql":
        return PgRepository(settings.pg_dsn)
    return JsonRepository(settings.json_storage_path)


__all__ = ["BaseRepository", "JsonRepository", "PgRepository", "create_repository"]
