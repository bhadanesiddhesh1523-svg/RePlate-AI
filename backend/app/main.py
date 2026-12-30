from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.responses import HTMLResponse, JSONResponse

from app.api.v1.router import api_v1_router
from app.api.v1.routes.health import router as health_router
from app.core.config import get_settings
from app.core.errors import register_exception_handlers
from app.core.logging import configure_logging
from app.core.middleware import RequestIdMiddleware


def create_app() -> FastAPI:
    """Build and configure the FastAPI application."""
    settings = get_settings()
    configure_logging()

    expose_docs = settings.APP_ENV != "production"
    app = FastAPI(
        title="RescueBite AI API",
        version="0.1.0",
        docs_url="/api/v1/docs" if expose_docs else None,
        redoc_url=None,
        openapi_url="/api/v1/openapi.json" if expose_docs else None,
    )

    app.add_middleware(RequestIdMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=[
            "Authorization",
            "Content-Type",
            "X-CSRF-Token",
            "Idempotency-Key",
            "X-Request-ID",
        ],
        expose_headers=["X-Request-ID", "X-Next-Cursor"],
    )

    register_exception_handlers(app)
    app.include_router(api_v1_router)
    # Root-level probes for container/platform health checks
    app.include_router(health_router, include_in_schema=False)

    if expose_docs:
        @app.get("/docs", include_in_schema=False)
        async def root_swagger_ui() -> HTMLResponse:
            return get_swagger_ui_html(
                openapi_url="/openapi.json",
                title=f"{app.title} - Swagger UI",
            )

        @app.get("/openapi.json", include_in_schema=False)
        async def root_openapi_json() -> JSONResponse:
            return JSONResponse(app.openapi())

    return app


app = create_app()
