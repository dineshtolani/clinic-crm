import asyncpg
import redis.asyncio as aioredis
from typing import Optional, AsyncGenerator
from uuid import UUID
from contextlib import asynccontextmanager
import logging

from .config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

_pool: Optional[asyncpg.Pool] = None
_redis_pool: Optional[aioredis.Redis] = None


async def get_pool() -> asyncpg.Pool:
    global _pool
    if _pool is None:
        _pool = await asyncpg.create_pool(
            settings.database_url,
            min_size=5,
            max_size=20,
            command_timeout=60,
        )
    return _pool


async def close_pool():
    global _pool, _redis_pool
    if _pool:
        await _pool.close()
        _pool = None
    if _redis_pool:
        await _redis_pool.close()
        _redis_pool = None


async def get_redis() -> aioredis.Redis:
    """Singleton Redis connection pool."""
    global _redis_pool
    if _redis_pool is None:
        _redis_pool = aioredis.from_url(
            settings.redis_url,
            decode_responses=True,
            max_connections=20,
        )
    return _redis_pool


async def execute_query(
    query: str,
    *args,
    fetch_one: bool = False,
    fetch_all: bool = False,
    tenant_id: Optional[UUID] = None,
):
    """Execute query with RLS tenant context."""
    pool = await get_pool()
    async with pool.acquire() as conn:
        if tenant_id:
            await conn.execute(
                "SET LOCAL app.current_tenant = $1", str(tenant_id)
            )
        if fetch_one:
            return await conn.fetchrow(query, *args)
        elif fetch_all:
            return await conn.fetch(query, *args)
        else:
            return await conn.execute(query, *args)


async def execute_in_transaction(
    tenant_id: UUID,
    *operations,
):
    """Execute multiple operations in a transaction with tenant context."""
    pool = await get_pool()
    async with pool.acquire() as conn:
        async with conn.transaction():
            await conn.execute(
                "SET LOCAL app.current_tenant = $1", str(tenant_id)
            )
            results = []
            for op in operations:
                if isinstance(op, tuple):
                    query, args = op[0], op[1:]
                    result = await conn.fetch(query, *args)
                    results.append(result)
                else:
                    result = await conn.fetch(op)
                    results.append(result)
            return results


@asynccontextmanager
async def get_db_connection(tenant_id: Optional[UUID] = None) -> AsyncGenerator[asyncpg.Connection, None]:
    """Get a database connection with optional tenant context."""
    pool = await get_pool()
    async with pool.acquire() as conn:
        if tenant_id:
            await conn.execute(
                "SET LOCAL app.current_tenant = $1", str(tenant_id)
            )
        yield conn
