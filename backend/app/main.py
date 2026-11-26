import logging
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware

from .config import CORS_ORIGINS, IS_PRODUCTION
from .core.csrf import CSRFMiddleware
from .core.rate_limit import limiter
from .core.security_headers import SecurityHeadersMiddleware
from .core.spa import PageNavigationMiddleware, find_dist_file, find_frontend_dist
from .routers import setup, admin, organizers, organizer, investigator, system_alerts

logging.basicConfig(level=logging.INFO)

app = FastAPI(
    title="Study Randomizer API",
    docs_url=None if IS_PRODUCTION else "/docs",
    redoc_url=None if IS_PRODUCTION else "/redoc",
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# Set only for same-origin deploys; in local dev Vite serves the frontend.
frontend_dist = find_frontend_dist()

# Middleware added first runs innermost. This one must stay first so that the pages
# it returns still pass through SecurityHeadersMiddleware.
if frontend_dist:
    app.add_middleware(PageNavigationMiddleware, dist=frontend_dist)
app.add_middleware(SlowAPIMiddleware)

app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(CSRFMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(setup.router)
app.include_router(admin.router)
app.include_router(organizers.router)
app.include_router(organizer.router)
app.include_router(investigator.router)
app.include_router(system_alerts.public_router)
app.include_router(system_alerts.admin_router)


def _mount_frontend(app: FastAPI, dist: Path) -> None:
    """Serve the built React app from the same origin (Docker / single-domain deploy)."""
    index_html = dist / "index.html"

    @app.get("/{full_path:path}")
    async def serve_spa(full_path: str):
        return FileResponse(find_dist_file(dist, full_path) or index_html)


# Registered after the routers so that API routes take precedence.
if frontend_dist:
    _mount_frontend(app, frontend_dist)
