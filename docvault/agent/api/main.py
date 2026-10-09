from __future__ import annotations

from fastapi import FastAPI
from fastapi.responses import Response
from fastapi.middleware.cors import CORSMiddleware

from docvault.agent.core.database import init_db
from docvault.agent.core.logging_config import configure_logging

from .dashboard import dashboard_response
from .events import router as events_router
from .routes_assistant import router as assistant_router
from .routes_email import router as email_router
from .routes_insights import router as insights_router
from .routes_documents import router as documents_router
from .routes_drive import router as drive_router
from .routes_review import router as review_router
from .routes_scanner import router as scanner_router
from .routes_search import router as search_router
from .routes_system import router as system_router
from .routes_tools import router as tools_router


def create_app() -> FastAPI:
    configure_logging()
    init_db()
    app = FastAPI(title="DocVault API", version="0.4.0")
    app.add_middleware(
        CORSMiddleware,
        allow_origin_regex=r"^chrome-extension://[a-p]{32}$",
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["X-API-Token", "Content-Type"],
    )

    @app.get("/")
    def root():
        return dashboard_response()

    @app.get("/favicon.ico", include_in_schema=False)
    def favicon():
        return Response(status_code=204)

    app.include_router(system_router)
    app.include_router(assistant_router)
    app.include_router(insights_router)
    app.include_router(documents_router)
    app.include_router(drive_router)
    app.include_router(scanner_router)
    app.include_router(search_router)
    app.include_router(review_router)
    app.include_router(events_router)
    app.include_router(tools_router)
    app.include_router(email_router)
    return app


app = create_app()
