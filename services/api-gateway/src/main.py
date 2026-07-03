from fastapi import FastAPI, Request, Response, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from contextlib import asynccontextmanager
import httpx
import time
import json
import logging
import sys
import redis.asyncio as aioredis
from jose import JWTError, jwt
from typing import Optional, Set

from .config import get_settings

settings = get_settings()

# Structured logging
logging.basicConfig(
    level=logging.INFO,
    format='{"time":"%(asctime)s","level":"%(levelname)s","service":"api-gateway","message":"%(message)s"}',
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger(__name__)

# Headers to filter from internal responses (never expose to clients)
INTERNAL_HEADERS: Set[str] = {
    "server", "x-powered-by", "transfer-encoding", "connection",
    "keep-alive", "content-encoding", "x-request-id", "x-runtime",
    "x-host", "x-forwarded-for", "x-forwarded-proto", "x-real-ip",
    "host", "accept-encoding",
}

_redis_pool: Optional[aioredis.Redis] = None


async def get_redis() -> aioredis.Redis:
    global _redis_pool
    if _redis_pool is None:
        _redis_pool = aioredis.from_url(
            settings.redis_url,
            decode_responses=True,
            max_connections=20,
        )
    return _redis_pool


def decode_token(token: str) -> Optional[dict]:
    try:
        return jwt.decode(token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm])
    except JWTError:
        return None


def filter_response_headers(headers) -> dict:
    """Filter out internal headers before sending to client."""
    return {
        k.lower(): v
        for k, v in headers.items()
        if k.lower() not in INTERNAL_HEADERS
    }


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.http_client = httpx.AsyncClient(timeout=90.0)
    logger.info("API Gateway started")
    yield
    await app.state.http_client.aclose()
    if _redis_pool:
        await _redis_pool.close()
    logger.info("API Gateway stopped")


app = FastAPI(
    title="Clinic CRM - API Gateway",
    description="HIPAA-compliant API Gateway with JWT validation and rate limiting",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ─── JWT Validation Middleware ────────────────────────────────

@app.middleware("http")
async def auth_middleware(request: Request, call_next):
    path = request.url.path

    # Skip auth for public paths
    if path in settings.public_paths_list or path == "/" or path == "/health":
        return await call_next(request)

    # Skip auth for OPTIONS (CORS preflight)
    if request.method == "OPTIONS":
        return await call_next(request)

    # Extract and validate JWT
    auth_header = request.headers.get("authorization", "")
    if not auth_header.startswith("Bearer "):
        return JSONResponse(
            status_code=status.HTTP_401_UNAUTHORIZED,
            content={"detail": "Missing or invalid authorization header"},
        )

    token = auth_header[7:]
    payload = decode_token(token)
    if not payload:
        return JSONResponse(
            status_code=status.HTTP_401_UNAUTHORIZED,
            content={"detail": "Invalid or expired token"},
        )

    # Check if token is blacklisted
    redis = await get_redis()
    is_blacklisted = await redis.get(f"token:blacklist:{payload.get('jti')}")
    if is_blacklisted:
        return JSONResponse(
            status_code=status.HTTP_401_UNAUTHORIZED,
            content={"detail": "Token has been revoked"},
        )

    # Inject user info into request headers for downstream services
    request.state.user_id = payload.get("sub")
    request.state.tenant_id = payload.get("tenant_id")
    request.state.user_role = payload.get("role")

    return await call_next(request)


# ─── Rate Limiting Middleware ─────────────────────────────────

@app.middleware("http")
async def rate_limit_middleware(request: Request, call_next):
    client_ip = request.client.host if request.client else "unknown"
    redis = await get_redis()

    current_minute = int(time.time() // 60)
    key = f"rate_limit:{client_ip}:{current_minute}"

    count = await redis.incr(key)
    if count == 1:
        await redis.expire(key, 60)

    if count > settings.rate_limit_per_minute:
        return JSONResponse(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            content={"detail": "Rate limit exceeded. Please try again later."},
        )

    response = await call_next(request)
    response.headers["X-RateLimit-Limit"] = str(settings.rate_limit_per_minute)
    response.headers["X-RateLimit-Remaining"] = str(max(0, settings.rate_limit_per_minute - count))
    return response


# ─── Request Logging Middleware ───────────────────────────────

@app.middleware("http")
async def logging_middleware(request: Request, call_next):
    start_time = time.time()
    request_id = request.headers.get("x-request-id", str(int(time.time() * 1000)))

    response = await call_next(request)

    duration = time.time() - start_time
    logger.info(json.dumps({
        "method": request.method,
        "path": request.url.path,
        "status_code": response.status_code,
        "duration_ms": round(duration * 1000, 2),
        "client_ip": request.client.host if request.client else "unknown",
        "request_id": request_id,
    }))

    return response


# ─── Health Check ─────────────────────────────────────────────

@app.get("/health")
async def health_check():
    return {"status": "healthy", "service": "api-gateway"}


# ─── Auth Service Proxy ───────────────────────────────────────

@app.api_route("/api/v1/auth/{path:path}", methods=["GET", "POST", "PUT", "DELETE", "PATCH"])
async def proxy_auth(request: Request, path: str):
    client: httpx.AsyncClient = request.app.state.http_client

    url = f"{settings.auth_service_url}/api/v1/auth/{path}".rstrip("/")
    headers = filter_response_headers(request.headers)
    body = await request.body()

    try:
        response = await client.request(
            method=request.method,
            url=url,
            headers=headers,
            content=body,
            params=dict(request.query_params),
        )
        return Response(
            content=response.content,
            status_code=response.status_code,
            headers=filter_response_headers(response.headers),
        )
    except httpx.RequestError:
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"detail": "Auth service unavailable"},
        )


# ─── AI Gateway Proxy (JWT Required) ─────────────────────────

@app.api_route("/api/v1/ai/{path:path}", methods=["GET", "POST", "PUT", "DELETE", "PATCH"])
async def proxy_ai(request: Request, path: str):
    client: httpx.AsyncClient = request.app.state.http_client

    url = f"{settings.ai_gateway_url}/api/v1/ai/{path}".rstrip("/")

    # Forward user info as headers to AI Gateway
    headers = filter_response_headers(request.headers)
    if hasattr(request.state, "user_id"):
        headers["X-User-Id"] = request.state.user_id
        headers["X-Tenant-Id"] = request.state.tenant_id
        headers["X-User-Role"] = request.state.user_role

    body = await request.body()

    try:
        response = await client.request(
            method=request.method,
            url=url,
            headers=headers,
            content=body,
            params=dict(request.query_params),
        )
        return Response(
            content=response.content,
            status_code=response.status_code,
            headers=filter_response_headers(response.headers),
        )
    except httpx.RequestError:
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"detail": "AI Gateway unavailable"},
        )


@app.get("/")
async def root():
    return {
        "service": "api-gateway",
        "version": "1.0.0",
        "status": "running",
    }


# ─── Patient Management Proxy ────────────────────────────────

@app.api_route("/api/v1/patients/{path:path}", methods=["GET", "POST", "PUT", "DELETE", "PATCH"])
@app.api_route("/api/v1/patients", methods=["GET", "POST"])
async def proxy_patient_management(request: Request, path: str = ""):
    client: httpx.AsyncClient = request.app.state.http_client
    url = f"{settings.patient_management_url}/api/v1/patients/{path}".rstrip("/").rstrip("/")
    headers = filter_response_headers(request.headers)
    if hasattr(request.state, "user_id"):
        headers["X-User-Id"] = request.state.user_id
        headers["X-Tenant-Id"] = request.state.tenant_id
        headers["X-User-Role"] = request.state.user_role
    body = await request.body()
    try:
        response = await client.request(
            method=request.method, url=url, headers=headers,
            content=body, params=dict(request.query_params),
        )
        return Response(content=response.content, status_code=response.status_code,
                       headers=filter_response_headers(response.headers))
    except httpx.RequestError:
        return JSONResponse(status_code=503, content={"detail": "Patient management service unavailable"})


# ─── Clinical Operations Proxy ───────────────────────────────

@app.api_route("/api/v1/appointments/{path:path}", methods=["GET", "POST", "PUT", "DELETE", "PATCH"])
@app.api_route("/api/v1/appointments", methods=["GET", "POST"])
async def proxy_appointments(request: Request, path: str = ""):
    client: httpx.AsyncClient = request.app.state.http_client
    url = f"{settings.clinical_operations_url}/api/v1/appointments/{path}".rstrip("/")
    headers = filter_response_headers(request.headers)
    if hasattr(request.state, "user_id"):
        headers["X-User-Id"] = request.state.user_id
        headers["X-Tenant-Id"] = request.state.tenant_id
        headers["X-User-Role"] = request.state.user_role
    body = await request.body()
    try:
        response = await client.request(
            method=request.method, url=url, headers=headers,
            content=body, params=dict(request.query_params),
        )
        return Response(content=response.content, status_code=response.status_code,
                       headers=filter_response_headers(response.headers))
    except httpx.RequestError:
        return JSONResponse(status_code=503, content={"detail": "Clinical operations service unavailable"})


@app.api_route("/api/v1/encounters/{path:path}", methods=["GET", "POST", "PUT", "DELETE", "PATCH"])
@app.api_route("/api/v1/encounters", methods=["GET", "POST"])
async def proxy_encounters(request: Request, path: str = ""):
    client: httpx.AsyncClient = request.app.state.http_client
    url = f"{settings.clinical_operations_url}/api/v1/encounters/{path}".rstrip("/")
    headers = filter_response_headers(request.headers)
    if hasattr(request.state, "user_id"):
        headers["X-User-Id"] = request.state.user_id
        headers["X-Tenant-Id"] = request.state.tenant_id
        headers["X-User-Role"] = request.state.user_role
    body = await request.body()
    try:
        response = await client.request(
            method=request.method, url=url, headers=headers,
            content=body, params=dict(request.query_params),
        )
        return Response(content=response.content, status_code=response.status_code,
                       headers=filter_response_headers(response.headers))
    except httpx.RequestError:
        return JSONResponse(status_code=503, content={"detail": "Clinical operations service unavailable"})


# ─── Pharmacy Proxy ──────────────────────────────────────────

@app.api_route("/api/v1/prescriptions/{path:path}", methods=["GET", "POST", "PUT", "DELETE", "PATCH"])
@app.api_route("/api/v1/prescriptions", methods=["GET", "POST"])
async def proxy_prescriptions(request: Request, path: str = ""):
    client: httpx.AsyncClient = request.app.state.http_client
    url = f"{settings.pharmacy_url}/api/v1/prescriptions/{path}".rstrip("/")
    headers = filter_response_headers(request.headers)
    if hasattr(request.state, "user_id"):
        headers["X-User-Id"] = request.state.user_id
        headers["X-Tenant-Id"] = request.state.tenant_id
        headers["X-User-Role"] = request.state.user_role
    body = await request.body()
    try:
        response = await client.request(
            method=request.method, url=url, headers=headers,
            content=body, params=dict(request.query_params),
        )
        return Response(content=response.content, status_code=response.status_code,
                       headers=filter_response_headers(response.headers))
    except httpx.RequestError:
        return JSONResponse(status_code=503, content={"detail": "Pharmacy service unavailable"})


@app.api_route("/api/v1/medicines/{path:path}", methods=["GET", "POST", "PUT", "DELETE", "PATCH"])
@app.api_route("/api/v1/medicines", methods=["GET", "POST"])
async def proxy_medicines(request: Request, path: str = ""):
    client: httpx.AsyncClient = request.app.state.http_client
    url = f"{settings.pharmacy_url}/api/v1/medicines/{path}".rstrip("/")
    headers = filter_response_headers(request.headers)
    if hasattr(request.state, "user_id"):
        headers["X-User-Id"] = request.state.user_id
        headers["X-Tenant-Id"] = request.state.tenant_id
        headers["X-User-Role"] = request.state.user_role
    body = await request.body()
    try:
        response = await client.request(
            method=request.method, url=url, headers=headers,
            content=body, params=dict(request.query_params),
        )
        return Response(content=response.content, status_code=response.status_code,
                       headers=filter_response_headers(response.headers))
    except httpx.RequestError:
        return JSONResponse(status_code=503, content={"detail": "Pharmacy service unavailable"})


# ─── Notification Proxy ──────────────────────────────────────

@app.api_route("/api/v1/notifications/{path:path}", methods=["GET", "POST", "PUT", "DELETE", "PATCH"])
@app.api_route("/api/v1/notifications", methods=["GET", "POST"])
async def proxy_notifications(request: Request, path: str = ""):
    client: httpx.AsyncClient = request.app.state.http_client
    url = f"{settings.notification_url}/api/v1/notifications/{path}".rstrip("/")
    headers = filter_response_headers(request.headers)
    if hasattr(request.state, "user_id"):
        headers["X-User-Id"] = request.state.user_id
        headers["X-Tenant-Id"] = request.state.tenant_id
        headers["X-User-Role"] = request.state.user_role
    body = await request.body()
    try:
        response = await client.request(
            method=request.method, url=url, headers=headers,
            content=body, params=dict(request.query_params),
        )
        return Response(content=response.content, status_code=response.status_code,
                       headers=filter_response_headers(response.headers))
    except httpx.RequestError:
        return JSONResponse(status_code=503, content={"detail": "Notification service unavailable"})


# ─── Audit Proxy ─────────────────────────────────────────────

@app.api_route("/api/v1/audit/{path:path}", methods=["GET", "POST", "PUT", "DELETE", "PATCH"])
@app.api_route("/api/v1/audit", methods=["GET", "POST"])
async def proxy_audit(request: Request, path: str = ""):
    client: httpx.AsyncClient = request.app.state.http_client
    url = f"{settings.audit_url}/api/v1/audit/{path}".rstrip("/")
    headers = filter_response_headers(request.headers)
    if hasattr(request.state, "user_id"):
        headers["X-User-Id"] = request.state.user_id
        headers["X-Tenant-Id"] = request.state.tenant_id
        headers["X-User-Role"] = request.state.user_role
    body = await request.body()
    try:
        response = await client.request(
            method=request.method, url=url, headers=headers,
            content=body, params=dict(request.query_params),
        )
        return Response(content=response.content, status_code=response.status_code,
                       headers=filter_response_headers(response.headers))
    except httpx.RequestError:
        return JSONResponse(status_code=503, content={"detail": "Audit service unavailable"})
