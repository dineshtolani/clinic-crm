"""Shared database module for Phase 2 services."""
import asyncpg
import os
from typing import Optional


_pool: Optional[asyncpg.Pool] = None


async def get_pool() -> asyncpg.Pool:
    global _pool
    if _pool is None:
        _pool = await asyncpg.create_pool(
            host=os.getenv("POSTGRES_HOST", "postgres"),
            port=int(os.getenv("POSTGRES_PORT", 5432)),
            database=os.getenv("POSTGRES_DB", "clinic_crm"),
            user=os.getenv("POSTGRES_USER", "clinic_user"),
            password=os.getenv("POSTGRES_PASSWORD", "clinic_password"),
            min_size=5,
            max_size=20,
        )
    return _pool


async def close_pool():
    global _pool
    if _pool:
        await _pool.close()
        _pool = None


async def execute_query(query: str, *args, fetch: bool = True):
    pool = await get_pool()
    async with pool.acquire() as conn:
        # Set tenant context for RLS
        tenant_id = args[0] if args else None
        if tenant_id:
            await conn.execute("SET LOCAL app.current_tenant = $1", str(tenant_id))
        if fetch:
            return await conn.fetch(query, *args)
        else:
            return await conn.execute(query, *args)


async def execute_fetchrow(query: str, *args):
    pool = await get_pool()
    async with pool.acquire() as conn:
        tenant_id = args[0] if args else None
        if tenant_id:
            await conn.execute("SET LOCAL app.current_tenant = $1", str(tenant_id))
        return await conn.fetchrow(query, *args)


async def execute_fetchval(query: str, *args):
    pool = await get_pool()
    async with pool.acquire() as conn:
        tenant_id = args[0] if args else None
        if tenant_id:
            await conn.execute("SET LOCAL app.current_tenant = $1", str(tenant_id))
        return await conn.fetchval(query, *args)


async def execute_command(query: str, *args):
    pool = await get_pool()
    async with pool.acquire() as conn:
        tenant_id = args[0] if args else None
        if tenant_id:
            await conn.execute("SET LOCAL app.current_tenant = $1", str(tenant_id))
        return await conn.execute(query, *args)


async def log_audit(tenant_id: str, user_id: str, action: str, resource_type: str,
                    resource_id: str = None, old_values: dict = None, new_values: dict = None,
                    ip_address: str = None):
    await execute_query("""
        INSERT INTO audit_log (tenant_id, user_id, action, resource_type, resource_id,
                              old_values, new_values, ip_address)
        VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
    """, tenant_id, user_id, action, resource_type, resource_id,
        old_values, new_values, ip_address, fetch=False)
