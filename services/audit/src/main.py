"""Audit Service - Reporting, compliance export."""
import os
from fastapi import FastAPI, HTTPException, status, Request, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from contextlib import asynccontextmanager
from jose import JWTError, jwt
from typing import Optional, List
from pydantic import BaseModel, Field
from datetime import datetime, timedelta
from uuid import UUID
import json
import csv
import io
import logging
import sys

from shared.database import get_pool, close_pool

logging.basicConfig(
    level=logging.INFO,
    format='{"time":"%(asctime)s","level":"%(levelname)s","service":"audit","message":"%(message)s"}',
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger(__name__)

JWT_SECRET = os.getenv("JWT_SECRET_KEY", "change-me-use-openssl-rand-hex-32")
JWT_ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")


@asynccontextmanager
async def lifespan(app: FastAPI):
    await get_pool()
    logger.info("Audit Service started")
    yield
    await close_pool()
    logger.info("Audit Service stopped")


app = FastAPI(title='placeholder', version='1.0.0', lifespan=lifespan, redirect_slashes=False)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], allow_credentials=True,
    allow_methods=["*"], allow_headers=["*"],
)


# ─── Models ───────────────────────────────────────────────────

class AuditLogResponse(BaseModel):
    id: UUID
    tenant_id: UUID
    user_id: Optional[UUID] = None
    action: str
    resource_type: str
    resource_id: Optional[UUID] = None
    old_values: Optional[dict] = None
    new_values: Optional[dict] = None
    ip_address: Optional[str] = None
    user_agent: Optional[str] = None
    created_at: datetime


class AuditSummary(BaseModel):
    total_events: int
    by_action: dict
    by_resource: dict
    by_user: dict
    time_range: dict


class ComplianceReport(BaseModel):
    report_id: UUID
    generated_at: datetime
    period_start: datetime
    period_end: datetime
    total_access_events: int
    break_glass_events: int
    phi_access_events: int
    failed_access_attempts: int
    unique_users: int
    unique_patients_accessed: int
    top_accessed_resources: List[dict]
    summary: str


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


# ─── Audit Log Queries ───────────────────────────────────────

@app.get("/api/v1/audit/logs", response_model=List[AuditLogResponse])
async def list_audit_logs(
    request: Request,
    user_id: Optional[str] = None,
    action: Optional[str] = None,
    resource_type: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    page: int = Query(1, ge=1),
    limit: int = Query(50, ge=1, le=500),
):
    user = await get_current_user(request)
    if user["role"] not in ("clinic_admin", "hospital_admin", "doctor"):
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute("SET LOCAL app.current_tenant = '" + user["tenant_id"] + "'")

        query = "SELECT * FROM audit_log WHERE 1=1"
        params = []

        if user_id:
            params.append(user_id)
            query += f" AND user_id = ${len(params)}"
        if action:
            params.append(action)
            query += f" AND action = ${len(params)}"
        if resource_type:
            params.append(resource_type)
            query += f" AND resource_type = ${len(params)}"
        if start_date:
            params.append(start_date)
            query += f" AND created_at >= ${len(params)}"
        if end_date:
            params.append(end_date)
            query += f" AND created_at <= ${len(params)}"

        query += " ORDER BY created_at DESC"
        params.extend([limit, (page - 1) * limit])
        query += f" LIMIT ${len(params) - 1} OFFSET ${len(params)}"

        rows = await conn.fetch(query, *params)

    return [AuditLogResponse(**dict(r)) for r in rows]


@app.get("/api/v1/audit/summary", response_model=AuditSummary)
async def get_audit_summary(
    request: Request,
    days: int = Query(30, ge=1, le=365),
):
    user = await get_current_user(request)
    if user["role"] not in ("clinic_admin", "hospital_admin"):
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute("SET LOCAL app.current_tenant = '" + user["tenant_id"] + "'")

        cutoff = datetime.now() - timedelta(days=days)

        total = await conn.fetchval(
            "SELECT COUNT(*) FROM audit_log WHERE created_at >= $1", cutoff)

        action_rows = await conn.fetch(
            "SELECT action, COUNT(*) as count FROM audit_log WHERE created_at >= $1 GROUP BY action", cutoff)
        by_action = {r["action"]: r["count"] for r in action_rows}

        resource_rows = await conn.fetch(
            "SELECT resource_type, COUNT(*) as count FROM audit_log WHERE created_at >= $1 GROUP BY resource_type", cutoff)
        by_resource = {r["resource_type"]: r["count"] for r in resource_rows}

        user_rows = await conn.fetch(
            "SELECT user_id, COUNT(*) as count FROM audit_log WHERE created_at >= $1 GROUP BY user_id ORDER BY count DESC LIMIT 10", cutoff)
        by_user = {str(r["user_id"]): r["count"] for r in user_rows}

    return AuditSummary(
        total_events=total,
        by_action=by_action,
        by_resource=by_resource,
        by_user=by_user,
        time_range={"start": cutoff.isoformat(), "end": datetime.now().isoformat(), "days": days}
    )


@app.get("/api/v1/audit/user/{target_user_id}")
async def get_user_audit_trail(
    request: Request,
    target_user_id: str,
    page: int = Query(1, ge=1),
    limit: int = Query(50, ge=1, le=500),
):
    user = await get_current_user(request)
    if user["role"] not in ("clinic_admin", "hospital_admin"):
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute("SET LOCAL app.current_tenant = '" + user["tenant_id"] + "'")
        rows = await conn.fetch("""
            SELECT * FROM audit_log WHERE user_id = $1
            ORDER BY created_at DESC LIMIT $2 OFFSET $3
        """, target_user_id, limit, (page - 1) * limit)

        total = await conn.fetchval(
            "SELECT COUNT(*) FROM audit_log WHERE user_id = $1", target_user_id)

    return {
        "user_id": target_user_id,
        "total_events": total,
        "events": [AuditLogResponse(**dict(r)) for r in rows],
    }


@app.get("/api/v1/audit/resource/{resource_type}/{resource_id}")
async def get_resource_audit_trail(
    request: Request,
    resource_type: str,
    resource_id: str,
):
    user = await get_current_user(request)
    if user["role"] not in ("clinic_admin", "hospital_admin", "doctor"):
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute("SET LOCAL app.current_tenant = '" + user["tenant_id"] + "'")
        rows = await conn.fetch("""
            SELECT * FROM audit_log
            WHERE resource_type = $1 AND resource_id = $2
            ORDER BY created_at DESC
        """, resource_type, resource_id)

    return {
        "resource_type": resource_type,
        "resource_id": resource_id,
        "events": [AuditLogResponse(**dict(r)) for r in rows],
    }


# ─── Compliance Reports ──────────────────────────────────────

@app.get("/api/v1/audit/compliance-report", response_model=ComplianceReport)
async def generate_compliance_report(
    request: Request,
    start_date: str = Query(..., description="ISO format date"),
    end_date: str = Query(..., description="ISO format date"),
):
    user = await get_current_user(request)
    if user["role"] not in ("clinic_admin", "hospital_admin"):
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute("SET LOCAL app.current_tenant = '" + user["tenant_id"] + "'")

        total_access = await conn.fetchval("""
            SELECT COUNT(*) FROM audit_log
            WHERE created_at BETWEEN $1 AND $2
        """, start_date, end_date)

        break_glass = await conn.fetchval("""
            SELECT COUNT(*) FROM break_glass_events
            WHERE created_at BETWEEN $1 AND $2
        """, start_date, end_date)

        phi_access = await conn.fetchval("""
            SELECT COUNT(*) FROM patient_access_log
            WHERE created_at BETWEEN $1 AND $2
        """, start_date, end_date)

        unique_users = await conn.fetchval("""
            SELECT COUNT(DISTINCT user_id) FROM audit_log
            WHERE created_at BETWEEN $1 AND $2
        """, start_date, end_date)

        unique_patients = await conn.fetchval("""
            SELECT COUNT(DISTINCT patient_id) FROM patient_access_log
            WHERE created_at BETWEEN $1 AND $2
        """, start_date, end_date)

        top_resources = await conn.fetch("""
            SELECT resource_type, COUNT(*) as count
            FROM audit_log WHERE created_at BETWEEN $1 AND $2
            GROUP BY resource_type ORDER BY count DESC LIMIT 10
        """, start_date, end_date)

    report_id = UUID("00000000-0000-0000-0000-000000000000")

    return ComplianceReport(
        report_id=report_id,
        generated_at=datetime.now(),
        period_start=start_date,
        period_end=end_date,
        total_access_events=total_access,
        break_glass_events=break_glass,
        phi_access_events=phi_access,
        failed_access_attempts=0,
        unique_users=unique_users,
        unique_patients_accessed=unique_patients,
        top_accessed_resources=[{"type": r["resource_type"], "count": r["count"]} for r in top_resources],
        summary=f"Period {start_date} to {end_date}: {total_access} total events, {break_glass} break glass activations, {phi_access} PHI access events, {unique_users} unique users, {unique_patients} unique patients accessed."
    )


@app.get("/api/v1/audit/export/csv")
async def export_audit_csv(
    request: Request,
    start_date: str = Query(...),
    end_date: str = Query(...),
):
    user = await get_current_user(request)
    if user["role"] not in ("clinic_admin", "hospital_admin"):
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute("SET LOCAL app.current_tenant = '" + user["tenant_id"] + "'")
        rows = await conn.fetch("""
            SELECT al.*, u.email as user_email, u.role as user_role
            FROM audit_log al
            LEFT JOIN users u ON al.user_id = u.id
            WHERE al.created_at BETWEEN $1 AND $2
            ORDER BY al.created_at DESC
        """, start_date, end_date)

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["id", "timestamp", "user_email", "user_role", "action", "resource_type",
                     "resource_id", "ip_address", "old_values", "new_values"])
    for r in rows:
        writer.writerow([
            str(r["id"]), r["created_at"].isoformat(), r.get("user_email", ""),
            r.get("user_role", ""), r["action"], r["resource_type"],
            str(r["resource_id"]) if r["resource_id"] else "",
            str(r["ip_address"]) if r["ip_address"] else "",
            json.dumps(r["old_values"]) if r["old_values"] else "",
            json.dumps(r["new_values"]) if r["new_values"] else "",
        ])

    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename=audit_export_{start_date}_{end_date}.csv"}
    )


@app.get("/health")
async def health():
    return {"status": "healthy", "service": "audit"}
