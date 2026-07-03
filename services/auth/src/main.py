from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
import logging
import sys

from .config import get_settings
from .database import get_pool, close_pool
from .routes import router as auth_router

settings = get_settings()

# Structured logging
logging.basicConfig(
    level=logging.INFO,
    format='{"time":"%(asctime)s","level":"%(levelname)s","service":"auth","message":"%(message)s"}',
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting auth service...")
    await get_pool()
    logger.info("Database pool connected")
    yield
    await close_pool()
    logger.info("Auth service stopped")


app = FastAPI(
    title="Clinic CRM - Auth Service",
    description="HIPAA-compliant authentication and authorization service",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs" if settings.app_env == "development" else None,
    redoc_url="/redoc" if settings.app_env == "development" else None,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)


@app.get("/")
async def root():
    return {
        "service": "auth-service",
        "version": "1.0.0",
        "status": "running",
    }
