"""FastAPI application factory.

This is the entry point. It wires together:
- Routes (API endpoints)
- Middleware (CORS, rate limiting)
- Error handlers (catches exceptions → HTTP responses)
- Lifecycle events (startup/shutdown DB connections)
"""

import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from src.core.config import settings
from src.core.database import close_databases, init_databases
from src.core.exceptions import AppException


# ============================================================
# APP LIFECYCLE
# ============================================================

# Track app start time for uptime calculation
app_start_time: float = 0


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Runs on app startup and shutdown.

    Startup: connect to databases
    Shutdown: close all connections cleanly
    """
    global app_start_time
    app_start_time = time.time()

    # --- STARTUP ---
    await init_databases()
    print("✓ All databases connected")

    yield  # App is running, handling requests

    # --- SHUTDOWN ---
    await close_databases()
    print("✓ All connections closed")


# ============================================================
# CREATE APP
# ============================================================


def create_app() -> FastAPI:
    """App factory — creates and configures the FastAPI instance."""

    app = FastAPI(
        title="RAG LLMOps System",
        description="Production RAG with Model Routing, Caching, Guardrails, and Observability",
        version="0.1.0",
        lifespan=lifespan,
        docs_url="/docs",       # Swagger UI
        redoc_url="/redoc",     # ReDoc
    )

    # --- MIDDLEWARE ---
    setup_middleware(app)

    # --- ERROR HANDLERS ---
    setup_error_handlers(app)

    # --- ROUTES ---
    setup_routes(app)

    return app


# ============================================================
# MIDDLEWARE
# ============================================================


def setup_middleware(app: FastAPI):
    """Register all middleware."""

    # CORS — allow frontend to call backend
    origins = settings.CORS_ORIGINS.split(",")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )


# ============================================================
# ERROR HANDLERS
# ============================================================

# Maps our error codes to HTTP status codes
ERROR_STATUS_MAP = {
    "VALIDATION_ERROR": 400,
    "GUARDRAIL_BLOCKED": 400,
    "UNAUTHORIZED": 401,
    "NOT_FOUND": 404,
    "DUPLICATE": 409,
    "FILE_TOO_LARGE": 413,
    "RATE_LIMITED": 429,
    "SERVICE_UNAVAILABLE": 503,
    "INTERNAL_ERROR": 500,
}


def setup_error_handlers(app: FastAPI):
    """Register global exception handlers."""

    @app.exception_handler(AppException)
    async def app_exception_handler(request: Request, exc: AppException):
        """Catches all custom AppExceptions and returns proper JSON error."""
        status_code = ERROR_STATUS_MAP.get(exc.code, 500)
        return JSONResponse(
            status_code=status_code,
            content={
                "error": {
                    "code": exc.code,
                    "message": exc.message,
                }
            },
        )

    @app.exception_handler(Exception)
    async def generic_exception_handler(request: Request, exc: Exception):
        """Catches unexpected errors — returns 500 without leaking internals."""
        # Log the actual error (for debugging)
        print(f"[ERROR] Unhandled exception: {type(exc).__name__}: {exc}")

        return JSONResponse(
            status_code=500,
            content={
                "error": {
                    "code": "INTERNAL_ERROR",
                    "message": "An unexpected error occurred",
                }
            },
        )


# ============================================================
# ROUTES
# ============================================================


def setup_routes(app: FastAPI):
    """Register all API route modules."""

    from src.api.routes import ingest, query, admin, metrics

    # Health check (no prefix, no auth needed)
    @app.get("/health")
    async def health_check():
        """Basic health check endpoint."""
        global app_start_time
        uptime = int(time.time() - app_start_time)
        return {
            "status": "healthy",
            "uptime_seconds": uptime,
            "environment": settings.APP_ENV,
        }

    # API routes
    app.include_router(ingest.router, prefix="/api", tags=["Ingest"])
    app.include_router(query.router, prefix="/api", tags=["Query"])
    app.include_router(admin.router, prefix="/api/admin", tags=["Admin"])
    app.include_router(metrics.router, prefix="/api/metrics", tags=["Metrics"])


# ============================================================
# APP INSTANCE — used by uvicorn
# ============================================================

app = create_app()
