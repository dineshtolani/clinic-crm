from datetime import datetime, timedelta, timezone
from typing import Optional, Tuple
from uuid import UUID
import pyotp
import qrcode
import io
import base64
import secrets
import logging
from passlib.context import CryptContext
from jose import JWTError, jwt
from .config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


# ─── Password Hashing ─────────────────────────────────────────

def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)


# ─── JWT Token Management ─────────────────────────────────────

def create_access_token(
    user_id: UUID,
    tenant_id: UUID,
    role: str,
    expires_delta: Optional[timedelta] = None,
) -> str:
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(
            minutes=settings.jwt_access_token_expire_minutes
        )

    payload = {
        "sub": str(user_id),
        "tenant_id": str(tenant_id),
        "role": role,
        "type": "access",
        "exp": expire,
        "iat": datetime.now(timezone.utc),
        "jti": str(UUID(int=int.from_bytes(secrets.token_bytes(16), "big"))),
    }
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def create_refresh_token(user_id: UUID, tenant_id: UUID) -> Tuple[str, str]:
    """Returns (token, jti) so we can track revocation."""
    jti = str(UUID(int=int.from_bytes(secrets.token_bytes(16), "big")))
    expire = datetime.now(timezone.utc) + timedelta(
        days=settings.jwt_refresh_token_expire_days
    )

    payload = {
        "sub": str(user_id),
        "tenant_id": str(tenant_id),
        "type": "refresh",
        "exp": expire,
        "iat": datetime.now(timezone.utc),
        "jti": jti,
    }
    token = jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)
    return token, jti


def decode_token(token: str) -> Optional[dict]:
    try:
        payload = jwt.decode(
            token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm]
        )
        return payload
    except JWTError:
        return None


def create_token_pair(
    user_id: UUID, tenant_id: UUID, role: str
) -> Tuple[str, str, int, str]:
    """Returns (access_token, refresh_token, expires_in, refresh_jti)."""
    access_token = create_access_token(user_id, tenant_id, role)
    refresh_token, refresh_jti = create_refresh_token(user_id, tenant_id)
    expires_in = settings.jwt_access_token_expire_minutes * 60
    return access_token, refresh_token, expires_in, refresh_jti


# ─── MFA (TOTP) ──────────────────────────────────────────────

def generate_mfa_secret() -> str:
    return pyotp.random_base32()


def get_mfa_qr_code(secret: str, email: str) -> str:
    totp = pyotp.TOTP(secret)
    provisioning_uri = totp.provisioning_uri(
        name=email, issuer_name=settings.mfa_issuer_name
    )
    img = qrcode.make(provisioning_uri)
    buffer = io.BytesIO()
    img.save(buffer, format="PNG")
    buffer.seek(0)
    return base64.b64encode(buffer.getvalue()).decode()


def verify_mfa_code(secret: str, code: str) -> bool:
    totp = pyotp.TOTP(secret)
    return totp.verify(code, valid_window=1)


def generate_backup_codes(count: int = 8) -> list[str]:
    return [secrets.token_hex(4).upper() for _ in range(count)]


def hash_backup_code(code: str) -> str:
    """Hash a backup code for storage."""
    return pwd_context.hash(code)


def verify_backup_code(plain_code: str, hashed_code: str) -> bool:
    return pwd_context.verify(plain_code, hashed_code)


# ─── Role-Based Access Control ────────────────────────────────

ROLE_HIERARCHY = {
    "clinic_admin": 6,
    "hospital_admin": 5,
    "doctor": 4,
    "nurse": 3,
    "medical_store": 2,
    "patient": 1,
}

# Roles that can self-register (patients only)
SELF_REGISTRABLE_ROLES = {"patient"}

# Resource access matrix
RESOURCE_ACCESS = {
    "patients": {
        "patient": ["read_own"],
        "nurse": ["read", "update_vitals"],
        "doctor": ["read", "update", "create"],
        "medical_store": ["read"],
        "hospital_admin": ["read", "update", "delete"],
        "clinic_admin": ["read", "update", "delete", "admin"],
    },
    "prescriptions": {
        "patient": ["read_own"],
        "nurse": ["read"],
        "doctor": ["read", "create", "update"],
        "medical_store": ["read", "update_status"],
        "clinic_admin": ["read", "admin"],
    },
    "audit_log": {
        "hospital_admin": ["read"],
        "clinic_admin": ["read", "export"],
    },
    "users": {
        "clinic_admin": ["read", "create", "update", "delete"],
        "hospital_admin": ["read", "create", "update"],
    },
    "break_glass": {
        "doctor": ["request"],
        "nurse": ["request"],
        "hospital_admin": ["approve", "review"],
        "clinic_admin": ["approve", "review", "admin"],
    },
    "chat": {
        "patient": ["use_chatbot"],
        "nurse": ["use_chatbot", "clinical_support"],
        "doctor": ["use_chatbot", "clinical_support"],
        "medical_store": ["use_chatbot", "pharmacy_assistant"],
        "hospital_admin": ["use_chatbot", "admin_assistant"],
        "clinic_admin": ["use_chatbot", "admin_assistant"],
    },
}


def check_resource_access(role: str, resource: str, action: str) -> bool:
    if resource not in RESOURCE_ACCESS:
        return False
    if role not in RESOURCE_ACCESS[resource]:
        return False
    return action in RESOURCE_ACCESS[resource][role]


def require_role(minimum_role: str):
    min_level = ROLE_HIERARCHY.get(minimum_role, 0)

    def role_checker(role: str) -> bool:
        user_level = ROLE_HIERARCHY.get(role, 0)
        return user_level >= min_level

    return role_checker
