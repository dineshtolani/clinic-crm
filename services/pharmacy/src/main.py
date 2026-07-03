"""Pharmacy Service - Prescriptions, inventory, dispensing."""
import os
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

from shared.database import get_pool, close_pool, log_audit

logging.basicConfig(
    level=logging.INFO,
    format='{"time":"%(asctime)s","level":"%(levelname)s","service":"pharmacy","message":"%(message)s"}',
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger(__name__)

JWT_SECRET = os.getenv("JWT_SECRET_KEY", "change-me-use-openssl-rand-hex-32")
JWT_ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")


@asynccontextmanager
async def lifespan(app: FastAPI):
    await get_pool()
    logger.info("Pharmacy Service started")
    yield
    await close_pool()
    logger.info("Pharmacy Service stopped")


app = FastAPI(title='placeholder', version='1.0.0', lifespan=lifespan, redirect_slashes=False)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], allow_credentials=True,
    allow_methods=["*"], allow_headers=["*"],
)


# ─── Models ───────────────────────────────────────────────────

class PrescriptionCreate(BaseModel):
    patient_id: UUID
    doctor_id: UUID
    appointment_id: Optional[UUID] = None
    medication_name: str = Field(..., min_length=1, max_length=255)
    dosage: str = Field(..., min_length=1, max_length=100)
    frequency: str = Field(..., min_length=1, max_length=100)
    duration_days: Optional[int] = None
    refills_allowed: int = 0
    instructions: Optional[str] = None


class PrescriptionResponse(BaseModel):
    id: UUID
    tenant_id: UUID
    patient_id: UUID
    doctor_id: UUID
    appointment_id: Optional[UUID] = None
    medication_name: str
    dosage: str
    frequency: str
    duration_days: Optional[int] = None
    refills_allowed: int
    refills_used: int
    instructions: Optional[str] = None
    status: str
    prescribed_at: datetime
    expires_at: Optional[datetime] = None
    created_at: datetime


class PrescriptionDispense(BaseModel):
    prescription_id: UUID
    quantity: int = 1
    pharmacy_notes: Optional[str] = None


class MedicineCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    generic_name: Optional[str] = None
    category: Optional[str] = None
    manufacturer: Optional[str] = None
    dosage_form: Optional[str] = None
    strength: Optional[str] = None
    unit_price: Optional[float] = None
    stock_quantity: int = 0
    reorder_threshold: int = 10
    requires_prescription: bool = True


class MedicineUpdate(BaseModel):
    name: Optional[str] = None
    generic_name: Optional[str] = None
    category: Optional[str] = None
    manufacturer: Optional[str] = None
    dosage_form: Optional[str] = None
    strength: Optional[str] = None
    unit_price: Optional[float] = None
    stock_quantity: Optional[int] = None
    reorder_threshold: Optional[int] = None


class MedicineResponse(BaseModel):
    id: UUID
    tenant_id: UUID
    name: str
    generic_name: Optional[str] = None
    category: Optional[str] = None
    manufacturer: Optional[str] = None
    dosage_form: Optional[str] = None
    strength: Optional[str] = None
    unit_price: Optional[float] = None
    stock_quantity: int
    reorder_threshold: int
    requires_prescription: bool
    is_active: bool
    created_at: datetime


class StockAdjustment(BaseModel):
    medicine_id: UUID
    adjustment: int  # positive = restock, negative = dispensing
    reason: str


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


# ─── Prescriptions ───────────────────────────────────────────

@app.post("/api/v1/prescriptions", response_model=PrescriptionResponse, status_code=201)
async def create_prescription(request: Request, rx: PrescriptionCreate):
    user = await get_current_user(request)
    if user["role"] not in ("doctor", "nurse"):
        raise HTTPException(status_code=403, detail="Only doctors and nurses can prescribe")

    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute("SET LOCAL app.current_tenant = '" + user["tenant_id"] + "'")
        row = await conn.fetchrow("""
            INSERT INTO prescriptions (tenant_id, patient_id, doctor_id, appointment_id,
                                      medication_name, dosage, frequency, duration_days,
                                      refills_allowed, instructions)
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10) RETURNING *
        """, user["tenant_id"], str(rx.patient_id), str(rx.doctor_id),
            str(rx.appointment_id) if rx.appointment_id else None,
            rx.medication_name, rx.dosage, rx.frequency, rx.duration_days,
            rx.refills_allowed, rx.instructions)

    await log_audit(user["tenant_id"], user["user_id"], "create", "prescription", str(row["id"]),
                    new_values={"medication": rx.medication_name, "patient_id": str(rx.patient_id)})

    return PrescriptionResponse(**dict(row))


@app.get("/api/v1/prescriptions", response_model=List[PrescriptionResponse])
async def list_prescriptions(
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

        query = "SELECT * FROM prescriptions WHERE 1=1"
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

        query += " ORDER BY created_at DESC"
        params.extend([limit, (page - 1) * limit])
        query += f" LIMIT ${len(params) - 1} OFFSET ${len(params)}"

        rows = await conn.fetch(query, *params)

    return [PrescriptionResponse(**dict(r)) for r in rows]


@app.get("/api/v1/prescriptions/{prescription_id}", response_model=PrescriptionResponse)
async def get_prescription(request: Request, prescription_id: str):
    user = await get_current_user(request)
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute("SET LOCAL app.current_tenant = '" + user["tenant_id"] + "'")
        row = await conn.fetchrow("SELECT * FROM prescriptions WHERE id = $1", prescription_id)

    if not row:
        raise HTTPException(status_code=404, detail="Prescription not found")

    return PrescriptionResponse(**dict(row))


@app.post("/api/v1/prescriptions/{prescription_id}/dispense", response_model=PrescriptionResponse)
async def dispense_prescription(request: Request, prescription_id: str, dispense: PrescriptionDispense):
    user = await get_current_user(request)
    if user["role"] not in ("medical_store", "clinic_admin"):
        raise HTTPException(status_code=403, detail="Only pharmacy staff can dispense")

    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute("SET LOCAL app.current_tenant = '" + user["tenant_id"] + "'")

        # Check prescription exists and has refills
        rx = await conn.fetchrow("SELECT * FROM prescriptions WHERE id = $1", prescription_id)
        if not rx:
            raise HTTPException(status_code=404, detail="Prescription not found")
        if rx["refills_used"] >= rx["refills_allowed"]:
            raise HTTPException(status_code=400, detail="No refills remaining")

        # Update prescription
        row = await conn.fetchrow("""
            UPDATE prescriptions
            SET refills_used = refills_used + 1,
                status = CASE WHEN refills_used + 1 >= refills_allowed THEN 'completed' ELSE status END
            WHERE id = $1 RETURNING *
        """, prescription_id)

    await log_audit(user["tenant_id"], user["user_id"], "dispense", "prescription", prescription_id,
                    new_values={"quantity": dispense.quantity, "pharmacy_notes": dispense.pharmacy_notes})

    return PrescriptionResponse(**dict(row))


@app.post("/api/v1/prescriptions/{prescription_id}/cancel", response_model=PrescriptionResponse)
async def cancel_prescription(request: Request, prescription_id: str):
    user = await get_current_user(request)
    if user["role"] not in ("doctor", "clinic_admin"):
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute("SET LOCAL app.current_tenant = '" + user["tenant_id"] + "'")
        row = await conn.fetchrow("""
            UPDATE prescriptions SET status = 'cancelled'
            WHERE id = $1 AND status = 'active' RETURNING *
        """, prescription_id)

    if not row:
        raise HTTPException(status_code=404, detail="Prescription not found or cannot be cancelled")

    await log_audit(user["tenant_id"], user["user_id"], "cancel", "prescription", prescription_id)
    return PrescriptionResponse(**dict(row))


# ─── Medicine Inventory ──────────────────────────────────────

@app.post("/api/v1/medicines", response_model=MedicineResponse, status_code=201)
async def create_medicine(request: Request, medicine: MedicineCreate):
    user = await get_current_user(request)
    if user["role"] not in ("medical_store", "clinic_admin", "hospital_admin"):
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute("SET LOCAL app.current_tenant = '" + user["tenant_id"] + "'")
        row = await conn.fetchrow("""
            INSERT INTO medicines (tenant_id, name, generic_name, category, manufacturer,
                                  dosage_form, strength, unit_price, stock_quantity,
                                  reorder_threshold, requires_prescription)
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11) RETURNING *
        """, user["tenant_id"], medicine.name, medicine.generic_name, medicine.category,
            medicine.manufacturer, medicine.dosage_form, medicine.strength,
            medicine.unit_price, medicine.stock_quantity, medicine.reorder_threshold,
            medicine.requires_prescription)

    await log_audit(user["tenant_id"], user["user_id"], "create", "medicine", str(row["id"]),
                    new_values={"name": medicine.name, "stock": medicine.stock_quantity})

    return MedicineResponse(**dict(row))


@app.get("/api/v1/medicines", response_model=List[MedicineResponse])
async def list_medicines(
    request: Request,
    search: Optional[str] = Query(None, min_length=1),
    low_stock: bool = False,
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
):
    user = await get_current_user(request)
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute("SET LOCAL app.current_tenant = '" + user["tenant_id"] + "'")

        query = "SELECT * FROM medicines WHERE is_active = true"
        params = []

        if search:
            params.append(f"%{search}%")
            query += f" AND (name ILIKE ${len(params)} OR generic_name ILIKE ${len(params)})"
        if low_stock:
            query += " AND stock_quantity <= reorder_threshold"

        query += " ORDER BY name"
        params.extend([limit, (page - 1) * limit])
        query += f" LIMIT ${len(params) - 1} OFFSET ${len(params)}"

        rows = await conn.fetch(query, *params)

    return [MedicineResponse(**dict(r)) for r in rows]


@app.get("/api/v1/medicines/{medicine_id}", response_model=MedicineResponse)
async def get_medicine(request: Request, medicine_id: str):
    user = await get_current_user(request)
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute("SET LOCAL app.current_tenant = '" + user["tenant_id"] + "'")
        row = await conn.fetchrow("SELECT * FROM medicines WHERE id = $1", medicine_id)

    if not row:
        raise HTTPException(status_code=404, detail="Medicine not found")

    return MedicineResponse(**dict(row))


@app.put("/api/v1/medicines/{medicine_id}", response_model=MedicineResponse)
async def update_medicine(request: Request, medicine_id: str, updates: MedicineUpdate):
    user = await get_current_user(request)
    if user["role"] not in ("medical_store", "clinic_admin", "hospital_admin"):
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    update_data = updates.model_dump(exclude_none=True)
    if not update_data:
        raise HTTPException(status_code=400, detail="No fields to update")

    set_clauses = []
    values = [medicine_id]
    for i, (key, val) in enumerate(update_data.items(), start=2):
        set_clauses.append(f"{key} = ${i}")
        values.append(val)

    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute("SET LOCAL app.current_tenant = '" + user["tenant_id"] + "'")
        row = await conn.fetchrow(f"""
            UPDATE medicines SET {', '.join(set_clauses)}
            WHERE id = $1 RETURNING *
        """, *values)

    if not row:
        raise HTTPException(status_code=404, detail="Medicine not found")

    await log_audit(user["tenant_id"], user["user_id"], "update", "medicine", medicine_id,
                    new_values=update_data)
    return MedicineResponse(**dict(row))


@app.post("/api/v1/medicines/adjust-stock", response_model=MedicineResponse)
async def adjust_stock(request: Request, adjustment: StockAdjustment):
    user = await get_current_user(request)
    if user["role"] not in ("medical_store", "clinic_admin"):
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute("SET LOCAL app.current_tenant = '" + user["tenant_id"] + "'")

        # Check stock won't go negative
        current = await conn.fetchval(
            "SELECT stock_quantity FROM medicines WHERE id = $1", adjustment.medicine_id)
        if current is None:
            raise HTTPException(status_code=404, detail="Medicine not found")
        if current + adjustment.adjustment < 0:
            raise HTTPException(status_code=400, detail="Insufficient stock")

        row = await conn.fetchrow("""
            UPDATE medicines SET stock_quantity = stock_quantity + $1
            WHERE id = $2 RETURNING *
        """, adjustment.adjustment, adjustment.medicine_id)

    await log_audit(user["tenant_id"], user["user_id"], "adjust_stock", "medicine",
                    adjustment.medicine_id,
                    new_values={"adjustment": adjustment.adjustment, "reason": adjustment.reason,
                               "new_stock": row["stock_quantity"]})

    return MedicineResponse(**dict(row))


@app.get("/api/v1/medicines/alerts/low-stock")
async def low_stock_alerts(request: Request):
    user = await get_current_user(request)
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute("SET LOCAL app.current_tenant = '" + user["tenant_id"] + "'")
        rows = await conn.fetch("""
            SELECT * FROM medicines
            WHERE is_active = true AND stock_quantity <= reorder_threshold
            ORDER BY stock_quantity ASC
        """)

    return [{
        "id": str(r["id"]),
        "name": r["name"],
        "current_stock": r["stock_quantity"],
        "reorder_threshold": r["reorder_threshold"],
        "needs_reorder": True,
    } for r in rows]


@app.get("/health")
async def health():
    return {"status": "healthy", "service": "pharmacy"}
