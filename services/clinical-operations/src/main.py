"""Clinical Operations Service - Appointments, encounters, notes."""
import os
from fastapi import FastAPI, HTTPException, status, Request, Query
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
from jose import JWTError, jwt
from typing import Optional, List
from pydantic import BaseModel, Field
from datetime import datetime
from uuid import UUID
import json
import logging
import sys

from shared.database import get_pool, close_pool, log_audit

logging.basicConfig(
    level=logging.INFO,
    format='{"time":"%(asctime)s","level":"%(levelname)s","service":"clinical-operations","message":"%(message)s"}',
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger(__name__)

JWT_SECRET = os.getenv("JWT_SECRET_KEY", "change-me-use-openssl-rand-hex-32")
JWT_ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")


@asynccontextmanager
async def lifespan(app: FastAPI):
    await get_pool()
    logger.info("Clinical Operations Service started")
    yield
    await close_pool()
    logger.info("Clinical Operations Service stopped")


app = FastAPI(title='placeholder', version='1.0.0', lifespan=lifespan, redirect_slashes=False)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], allow_credentials=True,
    allow_methods=["*"], allow_headers=["*"],
)


# ─── Models ───────────────────────────────────────────────────

class AppointmentCreate(BaseModel):
    patient_id: UUID
    doctor_id: UUID
    appointment_type: str = Field(..., pattern=r"^(consultation|follow_up|emergency|procedure|telehealth)$")
    scheduled_at: datetime
    duration_minutes: int = 30
    reason: Optional[str] = None


class AppointmentUpdate(BaseModel):
    status: Optional[str] = Field(None, pattern=r"^(scheduled|confirmed|in_progress|completed|cancelled|no_show)$")
    scheduled_at: Optional[datetime] = None
    duration_minutes: Optional[int] = None
    reason: Optional[str] = None
    notes: Optional[str] = None


class AppointmentResponse(BaseModel):
    id: UUID
    tenant_id: UUID
    patient_id: UUID
    doctor_id: UUID
    appointment_type: str
    status: str
    scheduled_at: datetime
    duration_minutes: int
    reason: Optional[str] = None
    notes: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class EncounterCreate(BaseModel):
    appointment_id: UUID
    patient_id: UUID
    chief_complaint: Optional[str] = None
    history_of_present_illness: Optional[str] = None
    examination_findings: Optional[str] = None
    diagnosis: Optional[str] = None
    treatment_plan: Optional[str] = None
    notes: Optional[str] = None


class EncounterResponse(BaseModel):
    id: UUID
    tenant_id: UUID
    appointment_id: UUID
    patient_id: UUID
    doctor_id: UUID
    chief_complaint: Optional[str] = None
    history_of_present_illness: Optional[str] = None
    examination_findings: Optional[str] = None
    diagnosis: Optional[str] = None
    treatment_plan: Optional[str] = None
    notes: Optional[str] = None
    created_at: datetime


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


# ─── Appointments ────────────────────────────────────────────

@app.post("/api/v1/appointments", response_model=AppointmentResponse, status_code=201)
async def create_appointment(request: Request, appt: AppointmentCreate):
    user = await get_current_user(request)
    if user["role"] not in ("clinic_admin", "hospital_admin", "doctor", "nurse"):
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute("SET LOCAL app.current_tenant = '" + user["tenant_id"] + "'")
        row = await conn.fetchrow("""
            INSERT INTO appointments (tenant_id, patient_id, doctor_id, appointment_type,
                                     scheduled_at, duration_minutes, reason)
            VALUES ($1, $2, $3, $4, $5, $6, $7) RETURNING *
        """, user["tenant_id"], str(appt.patient_id), str(appt.doctor_id),
            appt.appointment_type, appt.scheduled_at, appt.duration_minutes, appt.reason)

    await log_audit(user["tenant_id"], user["user_id"], "create", "appointment", str(row["id"]),
                    new_values={"patient_id": str(appt.patient_id), "doctor_id": str(appt.doctor_id)})

    return AppointmentResponse(**dict(row))


@app.get("/api/v1/appointments", response_model=List[AppointmentResponse])
async def list_appointments(
    request: Request,
    patient_id: Optional[str] = None,
    doctor_id: Optional[str] = None,
    status_filter: Optional[str] = Query(None, alias="status"),
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
):
    user = await get_current_user(request)
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute("SET LOCAL app.current_tenant = '" + user["tenant_id"] + "'")

        query = "SELECT * FROM appointments WHERE 1=1"
        params = []

        if patient_id:
            params.append(patient_id)
            query += f" AND patient_id = ${len(params)}"
        if doctor_id:
            params.append(doctor_id)
            query += f" AND doctor_id = ${len(params)}"
        if status_filter:
            params.append(status_filter)
            query += f" AND status = ${len(params)}"

        query += " ORDER BY scheduled_at DESC"
        params.extend([limit, (page - 1) * limit])
        query += f" LIMIT ${len(params) - 1} OFFSET ${len(params)}"

        rows = await conn.fetch(query, *params)

    return [AppointmentResponse(**dict(r)) for r in rows]


@app.get("/api/v1/appointments/{appointment_id}", response_model=AppointmentResponse)
async def get_appointment(request: Request, appointment_id: str):
    user = await get_current_user(request)
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute("SET LOCAL app.current_tenant = '" + user["tenant_id"] + "'")
        row = await conn.fetchrow("SELECT * FROM appointments WHERE id = $1", appointment_id)

    if not row:
        raise HTTPException(status_code=404, detail="Appointment not found")

    return AppointmentResponse(**dict(row))


@app.put("/api/v1/appointments/{appointment_id}", response_model=AppointmentResponse)
async def update_appointment(request: Request, appointment_id: str, updates: AppointmentUpdate):
    user = await get_current_user(request)
    if user["role"] not in ("clinic_admin", "hospital_admin", "doctor", "nurse"):
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    update_data = updates.model_dump(exclude_none=True)
    if not update_data:
        raise HTTPException(status_code=400, detail="No fields to update")

    set_clauses = []
    values = [appointment_id]
    for i, (key, val) in enumerate(update_data.items(), start=2):
        set_clauses.append(f"{key} = ${i}")
        values.append(val)

    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute("SET LOCAL app.current_tenant = '" + user["tenant_id"] + "'")
        row = await conn.fetchrow(f"""
            UPDATE appointments SET {', '.join(set_clauses)}
            WHERE id = $1 RETURNING *
        """, *values)

    if not row:
        raise HTTPException(status_code=404, detail="Appointment not found")

    await log_audit(user["tenant_id"], user["user_id"], "update", "appointment", appointment_id,
                    new_values=update_data)
    return AppointmentResponse(**dict(row))


@app.post("/api/v1/appointments/{appointment_id}/cancel", response_model=AppointmentResponse)
async def cancel_appointment(request: Request, appointment_id: str):
    user = await get_current_user(request)
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute("SET LOCAL app.current_tenant = '" + user["tenant_id"] + "'")
        row = await conn.fetchrow("""
            UPDATE appointments SET status = 'cancelled'
            WHERE id = $1 AND status IN ('scheduled', 'confirmed') RETURNING *
        """, appointment_id)

    if not row:
        raise HTTPException(status_code=404, detail="Appointment not found or cannot be cancelled")

    await log_audit(user["tenant_id"], user["user_id"], "cancel", "appointment", appointment_id)
    return AppointmentResponse(**dict(row))


# ─── Encounters (Clinical Notes) ─────────────────────────────

@app.post("/api/v1/encounters", response_model=EncounterResponse, status_code=201)
async def create_encounter(request: Request, encounter: EncounterCreate):
    user = await get_current_user(request)
    if user["role"] not in ("doctor", "nurse"):
        raise HTTPException(status_code=403, detail="Only doctors and nurses can create encounters")

    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute("SET LOCAL app.current_tenant = '" + user["tenant_id"] + "'")
        row = await conn.fetchrow("""
            INSERT INTO encounters (tenant_id, appointment_id, patient_id, doctor_id,
                                   chief_complaint, history_of_present_illness,
                                   examination_findings, diagnosis, treatment_plan, notes)
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10) RETURNING *
        """, user["tenant_id"], str(encounter.appointment_id), str(encounter.patient_id),
            user["user_id"], encounter.chief_complaint, encounter.history_of_present_illness,
            encounter.examination_findings, encounter.diagnosis, encounter.treatment_plan,
            encounter.notes)

    # Update appointment status to completed
    await conn.execute("""
        UPDATE appointments SET status = 'completed'
        WHERE id = $1 AND status IN ('in_progress', 'confirmed')
    """, str(encounter.appointment_id))

    await log_audit(user["tenant_id"], user["user_id"], "create", "encounter", str(row["id"]),
                    new_values={"patient_id": str(encounter.patient_id), "diagnosis": encounter.diagnosis})

    return EncounterResponse(**dict(row))


@app.get("/api/v1/encounters", response_model=List[EncounterResponse])
async def list_encounters(
    request: Request,
    patient_id: Optional[str] = None,
    doctor_id: Optional[str] = None,
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
):
    user = await get_current_user(request)
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute("SET LOCAL app.current_tenant = '" + user["tenant_id"] + "'")

        query = "SELECT * FROM encounters WHERE 1=1"
        params = []

        if patient_id:
            params.append(patient_id)
            query += f" AND patient_id = ${len(params)}"
        if doctor_id:
            params.append(doctor_id)
            query += f" AND doctor_id = ${len(params)}"

        query += " ORDER BY created_at DESC"
        params.extend([limit, (page - 1) * limit])
        query += f" LIMIT ${len(params) - 1} OFFSET ${len(params)}"

        rows = await conn.fetch(query, *params)

    return [EncounterResponse(**dict(r)) for r in rows]


@app.get("/api/v1/encounters/{encounter_id}", response_model=EncounterResponse)
async def get_encounter(request: Request, encounter_id: str):
    user = await get_current_user(request)
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute("SET LOCAL app.current_tenant = '" + user["tenant_id"] + "'")
        row = await conn.fetchrow("SELECT * FROM encounters WHERE id = $1", encounter_id)

    if not row:
        raise HTTPException(status_code=404, detail="Encounter not found")

    return EncounterResponse(**dict(row))


@app.get("/health")
async def health():
    return {"status": "healthy", "service": "clinical-operations"}
