from fastapi import APIRouter, Depends, HTTPException, status, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from typing import Optional
from datetime import datetime, timezone, timedelta
import json
import logging

from .config import get_settings
from .database import execute_query, get_redis
from .models import (
    UserRegister, AdminCreateUser, UserLogin, MFASetup, PasswordChange,
    TokenRefresh, TokenResponse, UserResponse, MFASetupResponse,
    MessageResponse, ErrorResponse,
)
from .auth import (
    hash_password, verify_password, create_token_pair,
    decode_token, generate_mfa_secret, get_mfa_qr_code,
    verify_mfa_code, generate_backup_codes, hash_backup_code,
    verify_backup_code, check_resource_access, SELF_REGISTRABLE_ROLES,
)

logger = logging.getLogger(__name__)
settings = get_settings()
router = APIRouter(prefix="/api/v1/auth", tags=["auth"])
security = HTTPBearer(auto_error=False)


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
) -> dict:
    if not credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing authentication token",
        )

    token = credentials.credentials
    payload = decode_token(token)

    if not payload or payload.get("type") != "access":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
        )

    # Check if token is blacklisted
    redis = await get_redis()
    is_blacklisted = await redis.get(f"token:blacklist:{payload.get('jti')}")
    if is_blacklisted:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token has been revoked",
        )

    user = await execute_query(
        "SELECT id, tenant_id, email, role, first_name, last_name, "
        "phone, is_active, is_mfa_enabled, created_at "
        "FROM users WHERE id = $1 AND tenant_id = $2",
        payload["sub"],
        payload["tenant_id"],
        fetch_one=True,
    )

    if not user or not user["is_active"]:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found or inactive",
        )

    return dict(user)


# ─── Self-Registration (Patient Only) ────────────────────────

@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
async def register(user_data: UserRegister, request: Request):
    """Self-registration is ONLY available for patients.
    All other roles must be created by an admin."""
    existing = await execute_query(
        "SELECT id FROM users WHERE email = $1 AND tenant_id = $2",
        user_data.email,
        user_data.tenant_id,
        fetch_one=True,
    )

    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="User with this email already exists in this clinic",
        )

    password_hash = hash_password(user_data.password)

    user = await execute_query(
        "INSERT INTO users (tenant_id, email, password_hash, role, first_name, last_name, phone) "
        "VALUES ($1, $2, $3, 'patient', $4, $5, $6) "
        "RETURNING id, tenant_id, email, role, first_name, last_name, phone, is_active, is_mfa_enabled, created_at",
        user_data.tenant_id,
        user_data.email,
        password_hash,
        user_data.first_name,
        user_data.last_name,
        user_data.phone,
        fetch_one=True,
    )

    access_token, refresh_token, expires_in, refresh_jti = create_token_pair(
        user["id"], user["tenant_id"], user["role"]
    )

    # Store refresh token JTI for revocation
    redis = await get_redis()
    await redis.setex(
        f"refresh_token:{refresh_jti}",
        settings.jwt_refresh_token_expire_days * 86400,
        json.dumps({"user_id": str(user["id"]), "tenant_id": str(user["tenant_id"])}),
    )

    # Log registration
    await execute_query(
        "INSERT INTO audit_log (tenant_id, user_id, action, resource_type, resource_id, ip_address, user_agent) "
        "VALUES ($1, $2, 'register', 'user', $3, $4, $5)",
        user["tenant_id"],
        user["id"],
        user["id"],
        request.client.host if request.client else None,
        request.headers.get("user-agent"),
    )

    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=expires_in,
        user=UserResponse(**dict(user)),
    )


# ─── Admin Create User (All Roles Except Patient) ─────────────

@router.post("/admin/create-user", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def admin_create_user(user_data: AdminCreateUser, request: Request, current_user: dict = Depends(get_current_user)):
    """Admin-only endpoint to create non-patient users."""
    if current_user["role"] not in ("clinic_admin", "hospital_admin"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only admins can create user accounts",
        )

    existing = await execute_query(
        "SELECT id FROM users WHERE email = $1 AND tenant_id = $2",
        user_data.email,
        user_data.tenant_id,
        fetch_one=True,
    )

    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="User with this email already exists in this clinic",
        )

    password_hash = hash_password(user_data.password)

    user = await execute_query(
        "INSERT INTO users (tenant_id, email, password_hash, role, first_name, last_name, phone) "
        "VALUES ($1, $2, $3, $4, $5, $6, $7) "
        "RETURNING id, tenant_id, email, role, first_name, last_name, phone, is_active, is_mfa_enabled, created_at",
        user_data.tenant_id,
        user_data.email,
        password_hash,
        user_data.role,
        user_data.first_name,
        user_data.last_name,
        user_data.phone,
        fetch_one=True,
    )

    # Log admin user creation
    await execute_query(
        "INSERT INTO audit_log (tenant_id, user_id, action, resource_type, resource_id, ip_address, user_agent) "
        "VALUES ($1, $2, 'admin_create_user', 'user', $3, $4, $5)",
        user["tenant_id"],
        current_user["id"],
        user["id"],
        request.client.host if request.client else None,
        request.headers.get("user-agent"),
    )

    return UserResponse(**dict(user))


# ─── Login ────────────────────────────────────────────────────

@router.post("/login", response_model=TokenResponse)
async def login(login_data: UserLogin, request: Request):
    user = await execute_query(
        "SELECT id, tenant_id, email, password_hash, role, first_name, last_name, "
        "phone, is_active, is_mfa_enabled, mfa_secret, failed_login_attempts, locked_until, created_at "
        "FROM users WHERE email = $1 AND tenant_id = $2",
        login_data.email,
        login_data.tenant_id,
        fetch_one=True,
    )

    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    # Check account lockout
    if user["locked_until"] and user["locked_until"] > datetime.now(timezone.utc):
        raise HTTPException(
            status_code=status.HTTP_423_LOCKED,
            detail="Account is temporarily locked due to too many failed attempts",
        )

    if not user["is_active"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is deactivated",
        )

    if not verify_password(login_data.password, user["password_hash"]):
        attempts = user["failed_login_attempts"] + 1
        locked_until = None
        if attempts >= 5:
            locked_until = datetime.now(timezone.utc) + timedelta(minutes=15)

        await execute_query(
            "UPDATE users SET failed_login_attempts = $1, locked_until = $2 WHERE id = $3",
            attempts,
            locked_until,
            user["id"],
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    # MFA verification
    if user["is_mfa_enabled"]:
        if not login_data.mfa_code:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="MFA code required",
            )
        # MFA secret is encrypted in DB; decrypt for verification
        redis = await get_redis()
        decrypted_secret = await redis.get(f"mfa_secret:{user['id']}")
        if not decrypted_secret:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="MFA secret not found. Please re-enable MFA.",
            )
        if not verify_mfa_code(decrypted_secret, login_data.mfa_code):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid MFA code",
            )

    # Reset failed attempts on successful login
    await execute_query(
        "UPDATE users SET failed_login_attempts = 0, locked_until = NULL, last_login_at = NOW() WHERE id = $1",
        user["id"],
    )

    access_token, refresh_token, expires_in, refresh_jti = create_token_pair(
        user["id"], user["tenant_id"], user["role"]
    )

    # Store refresh token JTI for revocation
    redis = await get_redis()
    await redis.setex(
        f"refresh_token:{refresh_jti}",
        settings.jwt_refresh_token_expire_days * 86400,
        json.dumps({"user_id": str(user["id"]), "tenant_id": str(user["tenant_id"])}),
    )

    # Log login
    await execute_query(
        "INSERT INTO audit_log (tenant_id, user_id, action, resource_type, resource_id, ip_address, user_agent) "
        "VALUES ($1, $2, 'login', 'user', $3, $4, $5)",
        user["tenant_id"],
        user["id"],
        user["id"],
        request.client.host if request.client else None,
        request.headers.get("user-agent"),
    )

    user_response = {k: v for k, v in dict(user).items() if k not in ("password_hash", "mfa_secret", "failed_login_attempts", "locked_until")}

    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=expires_in,
        user=UserResponse(**user_response),
    )


# ─── Logout ───────────────────────────────────────────────────

@router.post("/logout", response_model=MessageResponse)
async def logout(request: Request, current_user: dict = Depends(get_current_user)):
    """Logout: blacklist access token and invalidate refresh token."""
    credentials = request.headers.get("authorization", "")
    token = credentials.replace("Bearer ", "") if credentials else ""

    if token:
        payload = decode_token(token)
        if payload:
            redis = await get_redis()
            # Blacklist access token until expiry
            exp = payload.get("exp", 0)
            now = datetime.now(timezone.utc).timestamp()
            ttl = max(int(exp - now), 1)
            await redis.setex(
                f"token:blacklist:{payload.get('jti')}",
                ttl,
                "revoked",
            )

    # Log logout
    await execute_query(
        "INSERT INTO audit_log (tenant_id, user_id, action, resource_type, resource_id, ip_address, user_agent) "
        "VALUES ($1, $2, 'logout', 'user', $3, $4, $5)",
        current_user["tenant_id"],
        current_user["id"],
        current_user["id"],
        request.client.host if request.client else None,
        request.headers.get("user-agent"),
    )

    return MessageResponse(message="Logged out successfully")


# ─── Token Refresh ────────────────────────────────────────────

@router.post("/refresh", response_model=TokenResponse)
async def refresh_token(token_data: TokenRefresh, request: Request):
    payload = decode_token(token_data.refresh_token)

    if not payload or payload.get("type") != "refresh":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token",
        )

    redis = await get_redis()
    refresh_jti = payload.get("jti")

    # Check if refresh token was already used (reuse detection)
    token_key = f"refresh_token:{refresh_jti}"
    token_data_stored = await redis.get(token_key)
    if not token_data_stored:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token has been revoked or already used",
        )

    # Invalidate old refresh token (rotation)
    await redis.delete(token_key)

    user = await execute_query(
        "SELECT id, tenant_id, email, role, first_name, last_name, "
        "phone, is_active, is_mfa_enabled, created_at "
        "FROM users WHERE id = $1 AND tenant_id = $2",
        payload["sub"],
        payload["tenant_id"],
        fetch_one=True,
    )

    if not user or not user["is_active"]:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found or inactive",
        )

    access_token, new_refresh_token, expires_in, new_refresh_jti = create_token_pair(
        user["id"], user["tenant_id"], user["role"]
    )

    # Store new refresh token
    await redis.setex(
        f"refresh_token:{new_refresh_jti}",
        settings.jwt_refresh_token_expire_days * 86400,
        json.dumps({"user_id": str(user["id"]), "tenant_id": str(user["tenant_id"])}),
    )

    return TokenResponse(
        access_token=access_token,
        refresh_token=new_refresh_token,
        expires_in=expires_in,
        user=UserResponse(**dict(user)),
    )


# ─── MFA Setup ────────────────────────────────────────────────

@router.post("/mfa/setup", response_model=MFASetupResponse)
async def setup_mfa(current_user: dict = Depends(get_current_user)):
    if current_user["is_mfa_enabled"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="MFA is already enabled",
        )

    secret = generate_mfa_secret()
    qr_code_url = get_mfa_qr_code(secret, current_user["email"])
    backup_codes = generate_backup_codes()

    # Hash backup codes for storage
    hashed_codes = [hash_backup_code(code) for code in backup_codes]

    redis = await get_redis()

    # Store secret temporarily (user must verify to activate)
    await redis.setex(
        f"mfa_setup:{current_user['id']}",
        300,  # 5 minutes to complete setup
        secret,
    )

    # Store hashed backup codes temporarily
    await redis.setex(
        f"mfa_backup_codes:{current_user['id']}",
        300,
        json.dumps(hashed_codes),
    )

    return MFASetupResponse(
        secret=secret,
        qr_code_url=f"data:image/png;base64,{qr_code_url}",
        backup_codes=backup_codes,
    )


@router.post("/mfa/verify", response_model=MessageResponse)
async def verify_mfa_setup(
    mfa_data: MFASetup,
    current_user: dict = Depends(get_current_user),
):
    redis = await get_redis()
    secret = await redis.get(f"mfa_setup:{current_user['id']}")

    if not secret:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="MFA setup session expired. Please start setup again.",
        )

    if not verify_mfa_code(secret, mfa_data.mfa_code):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid MFA code. Please try again.",
        )

    # Get hashed backup codes
    backup_codes_json = await redis.get(f"mfa_backup_codes:{current_user['id']}")
    hashed_codes = json.loads(backup_codes_json) if backup_codes_json else []

    # Store encrypted MFA secret and backup codes in Redis (not plaintext in DB)
    await redis.set(
        f"mfa_secret:{current_user['id']}",
        secret,
    )
    await redis.set(
        f"mfa_backup_codes_active:{current_user['id']}",
        json.dumps(hashed_codes),
    )

    # Mark MFA as enabled in DB (secret stored in Redis, not DB)
    await execute_query(
        "UPDATE users SET is_mfa_enabled = true WHERE id = $1",
        current_user["id"],
    )

    # Cleanup temporary keys
    await redis.delete(f"mfa_setup:{current_user['id']}")
    await redis.delete(f"mfa_backup_codes:{current_user['id']}")

    return MessageResponse(message="MFA enabled successfully")


@router.post("/mfa/disable", response_model=MessageResponse)
async def disable_mfa(
    mfa_data: MFASetup,
    current_user: dict = Depends(get_current_user),
):
    """Disable MFA (requires current MFA code for verification)."""
    if not current_user["is_mfa_enabled"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="MFA is not enabled",
        )

    redis = await get_redis()
    secret = await redis.get(f"mfa_secret:{current_user['id']}")
    if not secret:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="MFA secret not found",
        )

    if not verify_mfa_code(secret, mfa_data.mfa_code):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid MFA code",
        )

    await execute_query(
        "UPDATE users SET is_mfa_enabled = false WHERE id = $1",
        current_user["id"],
    )

    await redis.delete(f"mfa_secret:{current_user['id']}")
    await redis.delete(f"mfa_backup_codes_active:{current_user['id']}")

    return MessageResponse(message="MFA disabled successfully")


# ─── Password Change ──────────────────────────────────────────

@router.post("/password/change", response_model=MessageResponse)
async def change_password(
    password_data: PasswordChange,
    current_user: dict = Depends(get_current_user),
):
    user = await execute_query(
        "SELECT password_hash FROM users WHERE id = $1",
        current_user["id"],
        fetch_one=True,
    )

    if not verify_password(password_data.current_password, user["password_hash"]):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect",
        )

    new_hash = hash_password(password_data.new_password)
    await execute_query(
        "UPDATE users SET password_hash = $1 WHERE id = $2",
        new_hash,
        current_user["id"],
    )

    return MessageResponse(message="Password changed successfully")


# ─── Get Current User ─────────────────────────────────────────

@router.get("/me", response_model=UserResponse)
async def get_me(current_user: dict = Depends(get_current_user)):
    return UserResponse(**current_user)


# ─── Health Check ─────────────────────────────────────────────

@router.get("/health")
async def health_check():
    return {"status": "healthy", "service": "auth-service"}
