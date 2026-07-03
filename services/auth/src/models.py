import re
import logging
from typing import Optional
from pydantic import BaseModel, EmailStr, Field, field_validator
from typing import List
from datetime import datetime
from uuid import UUID

logger = logging.getLogger(__name__)


# ─── Password Validation ──────────────────────────────────────

def validate_password_strength(password: str) -> str:
    """HIPAA-compliant password: 12+ chars, upper, lower, digit, special."""
    if len(password) < 12:
        raise ValueError("Password must be at least 12 characters long")
    if not re.search(r"[A-Z]", password):
        raise ValueError("Password must contain at least one uppercase letter")
    if not re.search(r"[a-z]", password):
        raise ValueError("Password must contain at least one lowercase letter")
    if not re.search(r"\d", password):
        raise ValueError("Password must contain at least one digit")
    if not re.search(r"[!@#$%^&*(),.?\":{}|<>]", password):
        raise ValueError("Password must contain at least one special character")
    return password


# ─── Request Models ───────────────────────────────────────────

class UserRegister(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=12, max_length=128)
    first_name: str = Field(..., min_length=1, max_length=100)
    last_name: str = Field(..., min_length=1, max_length=100)
    phone: Optional[str] = None
    tenant_id: UUID

    @field_validator("password")
    @classmethod
    def validate_password(cls, v):
        return validate_password_strength(v)


class AdminCreateUser(BaseModel):
    """Admin-only model for creating non-patient users."""
    email: EmailStr
    password: str = Field(..., min_length=12, max_length=128)
    first_name: str = Field(..., min_length=1, max_length=100)
    last_name: str = Field(..., min_length=1, max_length=100)
    role: str = Field(..., pattern=r"^(doctor|nurse|hospital_admin|medical_store|clinic_admin)$")
    phone: Optional[str] = None
    tenant_id: UUID

    @field_validator("password")
    @classmethod
    def validate_password(cls, v):
        return validate_password_strength(v)


class UserLogin(BaseModel):
    email: EmailStr
    password: str
    tenant_id: UUID
    mfa_code: Optional[str] = None


class MFASetup(BaseModel):
    mfa_code: str = Field(..., min_length=6, max_length=6)


class PasswordChange(BaseModel):
    current_password: str
    new_password: str = Field(..., min_length=12, max_length=128)

    @field_validator("new_password")
    @classmethod
    def validate_password(cls, v):
        return validate_password_strength(v)


class TokenRefresh(BaseModel):
    refresh_token: str


# ─── Response Models ──────────────────────────────────────────

class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
    user: "UserResponse"


class UserResponse(BaseModel):
    id: UUID
    tenant_id: UUID
    email: str
    role: str
    first_name: Optional[str]
    last_name: Optional[str]
    phone: Optional[str]
    is_active: bool
    is_mfa_enabled: bool
    created_at: datetime


class MFASetupResponse(BaseModel):
    secret: str
    qr_code_url: str
    backup_codes: List[str]


class MessageResponse(BaseModel):
    message: str
    success: bool = True


class ErrorResponse(BaseModel):
    detail: str
    error_code: str


# Update forward reference
TokenResponse.model_rebuild()
