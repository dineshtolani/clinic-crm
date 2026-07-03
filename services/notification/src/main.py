"""Notification Service - Email, SMS, push notifications."""
import os
import json
from fastapi import FastAPI, HTTPException, status, Request, Query
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
from jose import JWTError, jwt
from typing import Optional, List
from pydantic import BaseModel, Field
from datetime import datetime
from uuid import UUID
import logging
import sys

from shared.database import get_pool, close_pool

logging.basicConfig(
    level=logging.INFO,
    format='{"time":"%(asctime)s","level":"%(levelname)s","service":"notification","message":"%(message)s"}',
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger(__name__)

JWT_SECRET = os.getenv("JWT_SECRET_KEY", "change-me-use-openssl-rand-hex-32")
JWT_ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")


@asynccontextmanager
async def lifespan(app: FastAPI):
    await get_pool()
    logger.info("Notification Service started")
    yield
    await close_pool()
    logger.info("Notification Service stopped")


app = FastAPI(title='placeholder', version='1.0.0', lifespan=lifespan, redirect_slashes=False)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], allow_credentials=True,
    allow_methods=["*"], allow_headers=["*"],
)


# ─── Models ───────────────────────────────────────────────────

class NotificationCreate(BaseModel):
    user_id: UUID
    type: str = Field(..., pattern=r"^(appointment_reminder|prescription_ready|break_glass_alert|security_alert|system_notification|compliance_review)$")
    title: str = Field(..., min_length=1, max_length=255)
    message: str = Field(..., min_length=1)
    metadata: Optional[dict] = None


class NotificationResponse(BaseModel):
    id: UUID
    tenant_id: UUID
    user_id: UUID
    type: str
    title: str
    message: str
    is_read: bool
    metadata: Optional[dict] = None
    created_at: datetime
    read_at: Optional[datetime] = None


class BulkNotificationCreate(BaseModel):
    user_ids: List[UUID]
    type: str = Field(..., pattern=r"^(appointment_reminder|prescription_ready|break_glass_alert|security_alert|system_notification|compliance_review)$")
    title: str = Field(..., min_length=1, max_length=255)
    message: str = Field(..., min_length=1)
    metadata: Optional[dict] = None


# ─── Auth ─────────────────────────────────────────────────────

async def get_current_user(request: Request) -> dict:
    auth = request.headers.get("authorization", "")
    if not auth.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing token")
    try:
        payload = jwt.decode(auth[7:], JWT_SECRET, algorithms=[JWT_ALGORITHM])
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid token")
    return {
        "user_id": payload.get("sub"),
        "tenant_id": payload.get("tenant_id"),
        "role": payload.get("role"),
    }


# ─── Notifications ───────────────────────────────────────────

@app.post("/api/v1/notifications", response_model=NotificationResponse, status_code=201)
async def create_notification(request: Request, notification: NotificationCreate):
    user = await get_current_user(request)
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute("SET LOCAL app.current_tenant = '" + user["tenant_id"] + "'")
        row = await conn.fetchrow("""
            INSERT INTO notifications (tenant_id, user_id, type, title, message, metadata)
            VALUES ($1, $2, $3, $4, $5, $6) RETURNING *
        """, user["tenant_id"], str(notification.user_id), notification.type,
            notification.title, notification.message,
            str(notification.metadata) if notification.metadata else "{}")

    return NotificationResponse(**dict(row))


@app.post("/api/v1/notifications/bulk", response_model=List[NotificationResponse])
async def create_bulk_notifications(request: Request, bulk: BulkNotificationCreate):
    user = await get_current_user(request)
    pool = await get_pool()
    results = []
    async with pool.acquire() as conn:
        await conn.execute("SET LOCAL app.current_tenant = '" + user["tenant_id"] + "'")
        for uid in bulk.user_ids:
            row = await conn.fetchrow("""
                INSERT INTO notifications (tenant_id, user_id, type, title, message, metadata)
                VALUES ($1, $2, $3, $4, $5, $6) RETURNING *
            """, user["tenant_id"], str(uid), bulk.type, bulk.title, bulk.message,
                str(bulk.metadata) if bulk.metadata else "{}")
            results.append(NotificationResponse(**dict(row)))

    return results


@app.get("/api/v1/notifications", response_model=List[NotificationResponse])
async def list_notifications(
    request: Request,
    user_id: Optional[str] = None,
    unread_only: bool = False,
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
):
    user = await get_current_user(request)
    target_user = user_id or user["user_id"]

    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute("SET LOCAL app.current_tenant = '" + user["tenant_id"] + "'")

        query = "SELECT * FROM notifications WHERE user_id = $1"
        params = [target_user]

        if unread_only:
            query += " AND is_read = false"

        query += " ORDER BY created_at DESC"
        params.extend([limit, (page - 1) * limit])
        query += f" LIMIT ${len(params) - 1} OFFSET ${len(params)}"

        rows = await conn.fetch(query, *params)

    results = []
    for r in rows:
        data = dict(r)
        if isinstance(data.get("metadata"), str):
            try:
                data["metadata"] = json.loads(data["metadata"])
            except (json.JSONDecodeError, TypeError):
                data["metadata"] = None
        results.append(NotificationResponse(**data))
    return results


@app.get("/api/v1/notifications/unread-count")
async def get_unread_count(request: Request):
    user = await get_current_user(request)
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute("SET LOCAL app.current_tenant = '" + user["tenant_id"] + "'")
        count = await conn.fetchval(
            "SELECT COUNT(*) FROM notifications WHERE user_id = $1 AND is_read = false",
            user["user_id"])

    return {"unread_count": count}


@app.put("/api/v1/notifications/{notification_id}/read")
async def mark_as_read(request: Request, notification_id: str):
    user = await get_current_user(request)
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute("SET LOCAL app.current_tenant = '" + user["tenant_id"] + "'")
        result = await conn.execute("""
            UPDATE notifications SET is_read = true, read_at = NOW()
            WHERE id = $1 AND user_id = $2
        """, notification_id, user["user_id"])

    if result == "UPDATE 0":
        raise HTTPException(status_code=404, detail="Notification not found")

    return {"status": "marked as read"}


@app.put("/api/v1/notifications/read-all")
async def mark_all_as_read(request: Request):
    user = await get_current_user(request)
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute("SET LOCAL app.current_tenant = '" + user["tenant_id"] + "'")
        result = await conn.execute("""
            UPDATE notifications SET is_read = true, read_at = NOW()
            WHERE user_id = $1 AND is_read = false
        """, user["user_id"])

    return {"status": "all marked as read"}


@app.delete("/api/v1/notifications/{notification_id}")
async def delete_notification(request: Request, notification_id: str):
    user = await get_current_user(request)
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute("SET LOCAL app.current_tenant = '" + user["tenant_id"] + "'")
        result = await conn.execute(
            "DELETE FROM notifications WHERE id = $1 AND user_id = $2",
            notification_id, user["user_id"])

    if result == "DELETE 0":
        raise HTTPException(status_code=404, detail="Notification not found")

    return {"status": "deleted"}


@app.get("/health")
async def health():
    return {"status": "healthy", "service": "notification"}
