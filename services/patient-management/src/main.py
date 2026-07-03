"""Patient Management Service - CRUD, search, data versioning."""
import os
from fastapi import FastAPI, HTTPException, status, Request, Query
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
from jose import JWTError, jwt
from typing import Optional, List
from pydantic import BaseModel, Field
from datetime import datetime, date
from uuid import UUID
import json
import logging
import sys
import hashlib

from shared.database import get_pool, close_pool, execute_query, execute_fetchrow, log_audit

logging.basicConfig(
    level=logging.INFO,
    format='{"time":"%(asctime)s","level":"%(levelname)s","service":"patient-management","message":"%(message)s"}',
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger(__name__)

JWT_SECRET = os.getenv("JWT_SECRET_KEY", "change-me-use-openssl-rand-hex-32")
JWT_ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")


@asynccontextmanager
async def lifespan(app: FastAPI):
    await get_pool()
    logger.info("Patient Management Service started")
    yield
    await close_pool()
    logger.info("Patient Management Service stopped")


app = FastAPI(
    title="Patient Management Service",
    version="1.0.0",
    lifespan=lifespan,
    redirect_slashes=False,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], allow_credentials=True,
    allow_methods=["*"], allow_headers=["*"],
)


# ─── Models ───────────────────────────────────────────────────

class PatientCreate(BaseModel):
    first_name: str = Field(..., min_length=1, max_length=100)
    last_name: str = Field(..., min_length=1, max_length=100)
    date_of_birth: date
    gender: Optional[str] = None
    ssn: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    address: Optional[str] = None
    emergency_contact_name: Optional[str] = None
    emergency_contact_phone: Optional[str] = None
    insurance_provider: Optional[str] = None
    insurance_policy: Optional[str] = None


class PatientUpdate(BaseModel):
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    gender: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    address: Optional[str] = None
    emergency_contact_name: Optional[str] = None
    emergency_contact_phone: Optional[str] = None
    insurance_provider: Optional[str] = None
    insurance_policy: Optional[str] = None


class PatientResponse(BaseModel):
    id: UUID
    tenant_id: UUID
    user_id: Optional[UUID] = None
    mrn: str
    first_name: str
    last_name: str
    date_of_birth: date
    gender: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    emergency_contact_name: Optional[str] = None
    emergency_contact_phone: Optional[str] = None
    insurance_provider: Optional[str] = None
    primary_care_provider_id: Optional[UUID] = None
    is_active: bool = True
    created_at: datetime
    updated_at: datetime


class DataVersionCreate(BaseModel):
    data_category: str
    data: dict


class DataVersionResponse(BaseModel):
    id: UUID
    patient_id: UUID
    version_number: int
    data: dict
    data_category: str
    data_hash: str
    is_current: bool
    created_by: Optional[UUID] = None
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


# ─── Patient CRUD ─────────────────────────────────────────────

@app.post("/api/v1/patients", response_model=PatientResponse, status_code=201)
async def create_patient(request: Request, patient: PatientCreate):
    user = await get_current_user(request)
    if user["role"] not in ("clinic_admin", "hospital_admin", "doctor", "nurse"):
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    # Generate MRN
    tenant_id = user["tenant_id"]
    mrn = f"MRN-{hashlib.md5(f'{tenant_id}{datetime.now().isoformat()}'.encode()).hexdigest()[:10].upper()}"

    # Encrypt sensitive fields
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute("SET LOCAL app.current_tenant = '" + user["tenant_id"] + "'")

        row = await conn.fetchrow("""
            INSERT INTO patients (tenant_id, mrn, first_name, last_name, date_of_birth,
                                  gender, ssn_encrypted, phone, email, address_encrypted,
                                  emergency_contact_name, emergency_contact_phone,
                                  insurance_provider, insurance_policy_encrypted)
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14)
            RETURNING *
        """, user["tenant_id"], mrn, patient.first_name, patient.last_name,
            patient.date_of_birth, patient.gender, patient.ssn, patient.phone,
            patient.email, patient.address, patient.emergency_contact_name,
            patient.emergency_contact_phone, patient.insurance_provider,
            patient.insurance_policy)

    await log_audit(user["tenant_id"], user["user_id"], "create", "patient", str(row["id"]),
                    new_values={"mrn": mrn, "name": f"{patient.first_name} {patient.last_name}"})

    return PatientResponse(**dict(row))


@app.get("/api/v1/patients", response_model=List[PatientResponse])
async def list_patients(
    request: Request,
    search: Optional[str] = Query(None, min_length=1),
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
):
    user = await get_current_user(request)
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute("SET LOCAL app.current_tenant = '" + user["tenant_id"] + "'")

        if search:
            rows = await conn.fetch("""
                SELECT * FROM patients
                WHERE (first_name ILIKE $1 OR last_name ILIKE $1 OR mrn ILIKE $1 OR email ILIKE $1)
                ORDER BY created_at DESC LIMIT $2 OFFSET $3
            """, f"%{search}%", limit, (page - 1) * limit)
        else:
            rows = await conn.fetch("""
                SELECT * FROM patients ORDER BY created_at DESC LIMIT $1 OFFSET $2
            """, limit, (page - 1) * limit)

    return [PatientResponse(**dict(r)) for r in rows]


@app.get("/api/v1/patients/{patient_id}", response_model=PatientResponse)
async def get_patient(request: Request, patient_id: str):
    user = await get_current_user(request)
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute("SET LOCAL app.current_tenant = '" + user["tenant_id"] + "'")
        row = await conn.fetchrow("SELECT * FROM patients WHERE id = $1", patient_id)

    if not row:
        raise HTTPException(status_code=404, detail="Patient not found")

    await log_audit(user["tenant_id"], user["user_id"], "view", "patient", patient_id)
    return PatientResponse(**dict(row))


@app.put("/api/v1/patients/{patient_id}", response_model=PatientResponse)
async def update_patient(request: Request, patient_id: str, updates: PatientUpdate):
    user = await get_current_user(request)
    if user["role"] not in ("clinic_admin", "hospital_admin", "doctor", "nurse"):
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    update_data = updates.model_dump(exclude_none=True)
    if not update_data:
        raise HTTPException(status_code=400, detail="No fields to update")

    set_clauses = []
    values = [patient_id]
    for i, (key, val) in enumerate(update_data.items(), start=2):
        set_clauses.append(f"{key} = ${i}")
        values.append(val)

    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute("SET LOCAL app.current_tenant = '" + user["tenant_id"] + "'")
        row = await conn.fetchrow(f"""
            UPDATE patients SET {', '.join(set_clauses)}
            WHERE id = $1 RETURNING *
        """, *values)

    if not row:
        raise HTTPException(status_code=404, detail="Patient not found")

    await log_audit(user["tenant_id"], user["user_id"], "update", "patient", patient_id,
                    new_values=update_data)
    return PatientResponse(**dict(row))


@app.delete("/api/v1/patients/{patient_id}", status_code=204)
async def delete_patient(request: Request, patient_id: str):
    user = await get_current_user(request)
    if user["role"] not in ("clinic_admin", "hospital_admin"):
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute("SET LOCAL app.current_tenant = '" + user["tenant_id"] + "'")
        result = await conn.execute("UPDATE patients SET is_active = false WHERE id = $1", patient_id)

    if result == "UPDATE 0":
        raise HTTPException(status_code=404, detail="Patient not found")

    await log_audit(user["tenant_id"], user["user_id"], "soft_delete", "patient", patient_id)


# ─── Data Versioning ─────────────────────────────────────────

@app.post("/api/v1/patients/{patient_id}/versions", response_model=DataVersionResponse, status_code=201)
async def create_data_version(request: Request, patient_id: str, version: DataVersionCreate):
    user = await get_current_user(request)

    # Get current version number
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute("SET LOCAL app.current_tenant = '" + user["tenant_id"] + "'")
        current = await conn.fetchval("""
            SELECT COALESCE(MAX(version_number), 0)
            FROM patient_data_versions
            WHERE patient_id = $1 AND data_category = $2
        """, patient_id, version.data_category)

        # Mark old current as not current
        await conn.execute("""
            UPDATE patient_data_versions SET is_current = false
            WHERE patient_id = $1 AND data_category = $2 AND is_current = true
        """, patient_id, version.data_category)

        # Get previous version id
        prev_id = await conn.fetchval("""
            SELECT id FROM patient_data_versions
            WHERE patient_id = $1 AND data_category = $2 AND version_number = $3
        """, patient_id, version.data_category, current)

        row = await conn.fetchrow("""
            INSERT INTO patient_data_versions (tenant_id, patient_id, version_number, data,
                                              data_category, created_by, is_current, previous_version_id)
            VALUES ($1, $2, $3, $4, $5, $6, true, $7)
            RETURNING *
        """, user["tenant_id"], patient_id, current + 1, json.dumps(version.data),
            version.data_category, user["user_id"], prev_id)

    await log_audit(user["tenant_id"], user["user_id"], "create_version", "patient_data_version",
                    str(row["id"]), new_values={"category": version.data_category, "version": current + 1})

    return DataVersionResponse(**dict(row))


@app.get("/api/v1/patients/{patient_id}/versions", response_model=List[DataVersionResponse])
async def list_versions(
    request: Request, patient_id: str,
    category: Optional[str] = None,
    current_only: bool = False,
):
    user = await get_current_user(request)
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute("SET LOCAL app.current_tenant = '" + user["tenant_id"] + "'")

        query = "SELECT * FROM patient_data_versions WHERE patient_id = $1"
        params = [patient_id]

        if category:
            query += f" AND data_category = ${len(params) + 1}"
            params.append(category)
        if current_only:
            query += " AND is_current = true"

        query += " ORDER BY data_category, version_number DESC"
        rows = await conn.fetch(query, *params)

    return [DataVersionResponse(**dict(r)) for r in rows]


@app.get("/api/v1/patients/{patient_id}/versions/{version_id}", response_model=DataVersionResponse)
async def get_version(request: Request, patient_id: str, version_id: str):
    user = await get_current_user(request)
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute("SET LOCAL app.current_tenant = '" + user["tenant_id"] + "'")
        row = await conn.fetchrow(
            "SELECT * FROM patient_data_versions WHERE id = $1 AND patient_id = $2",
            version_id, patient_id)

    if not row:
        raise HTTPException(status_code=404, detail="Version not found")

    return DataVersionResponse(**dict(row))


@app.get("/api/v1/patients/{patient_id}/versions/{version_id}/chain")
async def get_version_chain(request: Request, patient_id: str, version_id: str):
    user = await get_current_user(request)
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute("SET LOCAL app.current_tenant = '" + user["tenant_id"] + "'")

        chain = []
        current_id = version_id
        while current_id:
            row = await conn.fetchrow(
                "SELECT id, version_number, data_category, data_hash, previous_version_id, created_at "
                "FROM patient_data_versions WHERE id = $1 AND patient_id = $2",
                current_id, patient_id)
            if not row:
                break
            chain.append({
                "id": str(row["id"]),
                "version": row["version_number"],
                "category": row["data_category"],
                "hash": row["data_hash"],
                "created_at": row["created_at"].isoformat(),
            })
            current_id = str(row["previous_version_id"]) if row["previous_version_id"] else None

    return {"patient_id": patient_id, "chain": chain}


@app.get("/api/v1/patients/{patient_id}/access-log")
async def get_access_log(
    request: Request, patient_id: str,
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
):
    user = await get_current_user(request)
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute("SET LOCAL app.current_tenant = '" + user["tenant_id"] + "'")
        rows = await conn.fetch("""
            SELECT pal.*, u.email as accessor_email, u.role as accessor_role
            FROM patient_access_log pal
            JOIN users u ON pal.accessed_by = u.id
            WHERE pal.patient_id = $1
            ORDER BY pal.created_at DESC
            LIMIT $2 OFFSET $3
        """, patient_id, limit, (page - 1) * limit)

    return [{
        "id": str(r["id"]),
        "access_type": r["access_type"],
        "resource_type": r["resource_type"],
        "accessed_by": r["accessor_email"],
        "accessor_role": r["accessor_role"],
        "access_purpose": r["access_purpose"],
        "created_at": r["created_at"].isoformat(),
    } for r in rows]


@app.get("/health")
async def health():
    return {"status": "healthy", "service": "patient-management"}
