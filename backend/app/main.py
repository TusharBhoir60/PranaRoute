"""FastAPI application factory."""

import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1 import auth, events, holds, hospitals, incidents, ranking, requests, simulation
from app.core.config import settings
from app.core.database import close_db
from app.core.errors import (
    PranaRouteException,
    generic_exception_handler,
    http_exception_handler,
    pranaroute_exception_handler,
)
from app.tasks.coordination import run_coordination_worker
from app.tasks.outbox import outbox_worker


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan."""
    workers = (
        asyncio.create_task(outbox_worker()),
        asyncio.create_task(run_coordination_worker()),
    )
    try:
        yield
    finally:
        for worker in workers:
            worker.cancel()
        await asyncio.gather(*workers, return_exceptions=True)
        await close_db()


def create_app() -> FastAPI:
    """Create FastAPI application."""
    if not settings.demo_mode:
        raise RuntimeError("PranaRoute requires synthetic demo mode")
    if settings.app_env in {"staging", "production"} and (
        len(settings.secret_key) < 32 or settings.secret_key == "dev-secret-change-in-production"
    ):
        raise RuntimeError(
            "Hosted demo requires a configured signing key of at least 32 characters"
        )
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
        try:
            response = await call_next(request)
        except Exception as exc:
            response = await generic_exception_handler(request, exc)
        response.headers["X-Correlation-ID"] = correlation_id
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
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
