import asyncpg
import json
import redis.asyncio as aioredis
from typing import Optional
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
            min_size=3,
            max_size=10,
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
    global _redis_pool
    if _redis_pool is None:
        _redis_pool = aioredis.from_url(
            settings.redis_url,
            decode_responses=True,
            max_connections=10,
        )
    return _redis_pool


async def execute_query(
    query: str,
    *args,
    fetch_one: bool = False,
    fetch_all: bool = False,
):
    pool = await get_pool()
    async with pool.acquire() as conn:
        if fetch_one:
            return await conn.fetchrow(query, *args)
        elif fetch_all:
            return await conn.fetch(query, *args)
        else:
            return await conn.execute(query, *args)


async def log_audit_event(
    tenant_id: str,
    user_id: str,
    action: str,
    resource_type: str,
    resource_id: str = None,
    metadata: dict = None,
    ip_address: str = None,
    user_agent: str = None,
):
    """Write an immutable audit log entry."""
    try:
        await execute_query(
            "INSERT INTO audit_log (tenant_id, user_id, action, resource_type, resource_id, ip_address, user_agent, metadata) "
            "VALUES ($1, $2, $3, $4, $5, $6, $7, $8)",
            tenant_id,
            user_id,
            action,
            resource_type,
            resource_id,
            ip_address,
            user_agent,
            json.dumps(metadata) if metadata else None,
        )
    except Exception as e:
        logger.error(f"Failed to write audit log: {e}")


async def log_chat_message(
    session_id: str,
    role: str,
    content: str,
    guardrail_result: dict = None,
):
    """Log a chat message to the database."""
    try:
        await execute_query(
            "INSERT INTO chat_messages (session_id, role, content, guardrail_result) "
            "VALUES ($1, $2, $3, $4)",
            session_id,
            role,
            content,
            json.dumps(guardrail_result) if guardrail_result else None,
        )
    except Exception as e:
        logger.error(f"Failed to log chat message: {e}")


async def get_or_create_session(
    tenant_id: str,
    user_id: str,
    session_type: str,
):
    """Get existing or create new chat session."""
    try:
        session = await execute_query(
            "SELECT id FROM chat_sessions WHERE user_id = $1 AND session_type = $2 AND is_active = true",
            user_id,
            session_type,
            fetch_one=True,
        )
        if session:
            return str(session["id"])

        session = await execute_query(
            "INSERT INTO chat_sessions (tenant_id, user_id, session_type) "
            "VALUES ($1, $2, $3) RETURNING id",
            tenant_id,
            user_id,
            session_type,
            fetch_one=True,
        )
        return str(session["id"])
    except Exception as e:
        logger.error(f"Failed to get/create session: {e}")
        return None


async def verify_user_exists(user_id: str, tenant_id: str) -> bool:
    """Verify user exists in database (don't trust JWT alone)."""
    try:
        user = await execute_query(
            "SELECT id FROM users WHERE id = $1 AND tenant_id = $2 AND is_active = true",
            user_id,
            tenant_id,
            fetch_one=True,
        )
        return user is not None
    except Exception as e:
        logger.error(f"Failed to verify user: {e}")
        return False
