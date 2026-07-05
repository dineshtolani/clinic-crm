from fastapi import FastAPI, Depends, HTTPException, status, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from contextlib import asynccontextmanager
from jose import JWTError, jwt
from typing import Optional, Dict, List
from collections import defaultdict
import time
import json
import logging
import sys

from .config import get_settings
from .models import ChatRequest, AIResponse, PolicyCheckRequest, PolicyCheckResponse
from .pipeline.core import pipeline
from .rag.pipeline import rag_pipeline
from .policies.engine import check_guardrails
from .database import (
    get_pool, close_pool, verify_user_exists,
    log_audit_event, get_or_create_session, log_chat_message,
)

settings = get_settings()
security = HTTPBearer()

# Structured logging
logging.basicConfig(
    level=logging.INFO,
    format='{"time":"%(asctime)s","level":"%(levelname)s","service":"ai-gateway","message":"%(message)s"}',
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger(__name__)

# ─── DDoS Mitigation: LLM-Specific Rate Limiter ──────────────
# Max AI calls per user per window (sliding window)
LLM_RATE_LIMIT = 5
LLM_RATE_WINDOW_SECONDS = 60
_llm_rate_store: Dict[str, List[float]] = defaultdict(list)

# ─── Circuit Breaker for Ollama ────────────────────────────────
_circuit_breaker_failures = 0
_circuit_breaker_open = False
_circuit_breaker_opened_at = 0.0
CIRCUIT_BREAKER_THRESHOLD = 3
CIRCUIT_BREAKER_COOLDOWN_SECONDS = 60


def _check_llm_rate_limit(user_id: str) -> bool:
    """Returns True if user is within rate limit."""
    now = time.time()
    cutoff = now - LLM_RATE_WINDOW_SECONDS
    _llm_rate_store[user_id] = [t for t in _llm_rate_store[user_id] if t > cutoff]
    if len(_llm_rate_store[user_id]) >= LLM_RATE_LIMIT:
        return False
    _llm_rate_store[user_id].append(now)
    return True


def _check_circuit_breaker() -> bool:
    """Returns True if circuit is closed (requests allowed)."""
    global _circuit_breaker_open, _circuit_breaker_opened_at
    if not _circuit_breaker_open:
        return True
    if time.time() - _circuit_breaker_opened_at > CIRCUIT_BREAKER_COOLDOWN_SECONDS:
        _circuit_breaker_open = False
        _circuit_breaker_failures = 0
        logger.info("Circuit breaker reset — allowing requests again")
        return True
    return False


def _record_circuit_breaker_failure():
    global _circuit_breaker_failures, _circuit_breaker_open, _circuit_breaker_opened_at
    _circuit_breaker_failures += 1
    if _circuit_breaker_failures >= CIRCUIT_BREAKER_THRESHOLD:
        _circuit_breaker_open = True
        _circuit_breaker_opened_at = time.time()
        logger.warning(f"Circuit breaker OPEN after {_circuit_breaker_failures} failures — blocking requests for {CIRCUIT_BREAKER_COOLDOWN_SECONDS}s")


def _record_circuit_breaker_success():
    global _circuit_breaker_failures
    _circuit_breaker_failures = max(0, _circuit_breaker_failures - 1)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting AI Gateway...")
    await get_pool()
    await rag_pipeline.initialize()
    logger.info("AI Gateway started")
    yield
    await close_pool()
    logger.info("AI Gateway stopped")


app = FastAPI(
    title="Clinic CRM - AI Gateway",
    description="HIPAA-compliant AI Gateway with 9-stage pipeline",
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


async def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials = Depends(security),
) -> dict:
    """Verify JWT AND validate user exists in database."""
    token = credentials.credentials
    try:
        payload = jwt.decode(
            token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm]
        )
    except JWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
        )

    user_id = payload.get("sub")
    tenant_id = payload.get("tenant_id")
    role = payload.get("role")

    if not user_id or not tenant_id or not role:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token payload",
        )

    # CRITICAL: Verify user actually exists in database
    if not await verify_user_exists(user_id, tenant_id):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found or inactive",
        )

    return {
        "id": user_id,
        "tenant_id": tenant_id,
        "role": role,
        "is_active": True,
    }


@app.post("/api/v1/ai/chat", response_model=AIResponse)
async def chat(request: ChatRequest, user: dict = Depends(get_current_user), req: Request = None):
    # Circuit breaker check
    if not _check_circuit_breaker():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="AI service temporarily unavailable. Please try again in a minute.",
        )

    # LLM-specific rate limit (stricter than general API)
    if not _check_llm_rate_limit(user["id"]):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"AI rate limit exceeded. Maximum {LLM_RATE_LIMIT} requests per minute.",
        )

    try:
        # Get or create session
        session_id = await get_or_create_session(
            user["tenant_id"], user["id"], request.session_type.value,
        )

        response = await pipeline.process(request, user)

        # Record success for circuit breaker
        _record_circuit_breaker_success()

        # Audit log the AI interaction
        await log_audit_event(
            tenant_id=user["tenant_id"],
            user_id=user["id"],
            action="ai_chat",
            resource_type="chat_message",
            resource_id=str(response.message_id),
            metadata={
                "session_type": request.session_type.value,
                "model_used": response.model_used,
                "guardrails_count": len(response.guardrails_applied),
                "processing_time_ms": response.processing_time_ms,
            },
            ip_address=req.client.host if req and req.client else None,
            user_agent=req.headers.get("user-agent") if req else None,
        )

        # Log the user message and assistant response
        await log_chat_message(session_id, "user", request.message)
        await log_chat_message(session_id, "assistant", response.response)

        return response
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )
    except PermissionError as e:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(e),
        )
    except Exception as e:
        _record_circuit_breaker_failure()
        logger.error(f"AI chat error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Internal server error",
        )


@app.post("/api/v1/ai/policy-check", response_model=PolicyCheckResponse)
async def policy_check(request: PolicyCheckRequest, user: dict = Depends(get_current_user)):
    guardrails = check_guardrails(
        request.content, request.session_type, request.user_role
    )

    from .policies.engine import get_highest_priority_action, format_disclaimer

    highest_action = get_highest_priority_action(guardrails)
    allowed = highest_action in ["ALLOW", "DISCLAIMER"]
    disclaimer = format_disclaimer(guardrails)

    return PolicyCheckResponse(
        allowed=allowed,
        guardrails=guardrails,
        disclaimer=disclaimer,
    )


@app.get("/api/v1/ai/health")
async def health_check():
    return {"status": "healthy", "service": "ai-gateway"}


@app.get("/health")
async def health():
    return {"status": "healthy", "service": "ai-gateway"}


@app.get("/")
async def root():
    return {
        "service": "ai-gateway",
        "version": "1.0.0",
        "status": "running",
    }
