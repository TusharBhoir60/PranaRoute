"""FastAPI application factory."""

import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1 import auth, events, holds, hospitals, incidents, ranking, requests, simulation
from app.core.config import settings
from app.core.database import close_db, init_db
from app.core.errors import (
    PranaRouteException,
    generic_exception_handler,
    http_exception_handler,
    pranaroute_exception_handler,
)
from app.tasks.outbox import start_outbox_worker


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan."""
    # Startup
    await init_db()
    # Start outbox delivery worker
    outbox_task = start_outbox_worker(interval=2.0)
    yield
    # Shutdown
    outbox_task.cancel()
    try:
        await outbox_task
    except asyncio.CancelledError:
        pass
    await close_db()


def create_app() -> FastAPI:
    """Create FastAPI application."""
    app = FastAPI(
        title="PranaRoute API",
        description="Synthetic Emergency Routing & Hospital Coordination Demo",
        version="0.1.0",
        lifespan=lifespan,
        docs_url="/docs" if settings.app_debug else None,
        redoc_url="/redoc" if settings.app_debug else None,
    )

    # CORS
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Exception handlers
    app.add_exception_handler(PranaRouteException, pranaroute_exception_handler)
    app.add_exception_handler(HTTPException, http_exception_handler)
    app.add_exception_handler(Exception, generic_exception_handler)

    # Middleware for correlation ID
    @app.middleware("http")
    async def add_correlation_id(request: Request, call_next):
        correlation_id = request.headers.get("X-Correlation-ID", "")
        if not correlation_id:
            import uuid

            correlation_id = str(uuid.uuid4())
        request.state.correlation_id = correlation_id
        response = await call_next(request)
        response.headers["X-Correlation-ID"] = correlation_id
        return response

    # Debug middleware to log Authorization header
    import logging
    logger = logging.getLogger("auth")

    @app.middleware("http")
    async def log_auth_header(request: Request, call_next):
        auth_header = request.headers.get("Authorization", "MISSING")
        if auth_header != "MISSING":
            # Log first 20 chars of token for debugging
            token_preview = auth_header[:20] + "..." if len(auth_header) > 20 else auth_header
            logger.debug(f"{request.method} {request.url.path} - Auth: {token_preview}")
        else:
            logger.debug(f"{request.method} {request.url.path} - NO AUTH HEADER")
        response = await call_next(request)
        return response

    # Health check
    @app.get("/health")
    async def health_check():
        return {"status": "ok", "demo_mode": settings.demo_mode}

    # API routes
    app.include_router(auth.router, prefix="/api/v1")
    app.include_router(incidents.router, prefix="/api/v1")
    app.include_router(ranking.router, prefix="/api/v1")
    app.include_router(requests.router, prefix="/api/v1")
    app.include_router(holds.router, prefix="/api/v1")
    app.include_router(hospitals.router, prefix="/api/v1")
    app.include_router(events.router, prefix="/api/v1")
    app.include_router(simulation.router, prefix="/api/v1")

    return app


app = create_app()
