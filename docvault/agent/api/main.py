from __future__ import annotations

from pathlib import Path
from fastapi import FastAPI
from fastapi.responses import Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware

from docvault.agent.core.database import init_db
from docvault.agent.core.logging_config import configure_logging

from .dashboard import dashboard_response
from .mobile import mobile_response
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
    app.add_middleware(GZipMiddleware, minimum_size=500)
    app.add_middleware(
        CORSMiddleware,
        allow_origin_regex=r"^chrome-extension://[a-p]{32}$",
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["X-API-Token", "Content-Type"],
    )

    STATIC_DIR = Path(__file__).resolve().parents[3] / "data" / "static"

    @app.get("/")
    def root():
        return dashboard_response()

    @app.get("/mobile")
    def mobile():
        return mobile_response()

    @app.get("/mobile/manifest.json")
    def mobile_manifest():
        return {
            "name": "DocVault Companion",
            "short_name": "DocVault",
            "start_url": "/mobile",
            "display": "standalone",
            "background_color": "#040a13",
            "theme_color": "#09182b",
            "description": "Secure Local-First Document Vault & Scanner (Patent 489839)",
            "icons": [
                {
                    "src": "/mobile/icon-192.png",
                    "sizes": "192x192",
                    "type": "image/png",
                    "purpose": "any maskable"
                },
                {
                    "src": "/mobile/icon-512.png",
                    "sizes": "512x512",
                    "type": "image/png",
                    "purpose": "any maskable"
                },
                {
                    "src": "/mobile/icon.svg",
                    "sizes": "any",
                    "type": "image/svg+xml"
                }
            ]
        }

    @app.get("/mobile/icon.svg", include_in_schema=False)
    def mobile_icon_svg():
        p = STATIC_DIR / "icon.svg"
        if p.exists():
            return Response(content=p.read_bytes(), media_type="image/svg+xml")
        return Response(status_code=404)

    @app.get("/mobile/icon-192.png", include_in_schema=False)
    def mobile_icon_192():
        p = STATIC_DIR / "icon-192.png"
        if p.exists():
            return Response(content=p.read_bytes(), media_type="image/png")
        return Response(status_code=404)

    @app.get("/mobile/icon-512.png", include_in_schema=False)
    def mobile_icon_512():
        p = STATIC_DIR / "icon-512.png"
        if p.exists():
            return Response(content=p.read_bytes(), media_type="image/png")
        return Response(status_code=404)

    @app.get("/favicon.ico", include_in_schema=False)
    def favicon():
        p = STATIC_DIR / "favicon.ico"
        if p.exists():
            return Response(content=p.read_bytes(), media_type="image/x-icon")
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
