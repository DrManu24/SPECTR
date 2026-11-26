"""
Serving the built React app from the same origin as the API.

Some page URLs are also GET API routes (/admin/audit-logs, for example). The two
are told apart by what the browser asks for: opening or refreshing a page asks for
a document, while the app's fetch() calls do not.
"""
import logging
import os
from pathlib import Path

from fastapi.responses import FileResponse
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request

# API URLs that people open directly in a browser.
BROWSER_API_PATHS = frozenset({"/health", "/docs", "/redoc", "/openapi.json"})

# The same URL also returns JSON to fetch(), so a cached page must never answer it.
PAGE_HEADERS = {"Cache-Control": "no-store", "Vary": "Accept"}


def find_frontend_dist() -> Path | None:
    """The built React app named by FRONTEND_DIST, if there is one."""
    value = os.environ.get("FRONTEND_DIST", "")
    if not value or not Path(value).is_dir():
        return None

    dist = Path(value).resolve()
    if not (dist / "index.html").is_file():
        logging.warning("FRONTEND_DIST set but index.html missing: %s", dist)
        return None
    return dist


def find_dist_file(dist: Path, relative_path: str) -> Path | None:
    """A file inside the build folder; None if missing or outside the folder."""
    if not relative_path:
        return None
    candidate = (dist / relative_path).resolve()
    try:
        candidate.relative_to(dist)
    except ValueError:
        return None
    return candidate if candidate.is_file() else None


def is_page_navigation(request: Request) -> bool:
    """True when a browser is opening a page, as opposed to calling the API."""
    if request.method != "GET":
        return False
    destination = request.headers.get("sec-fetch-dest")
    if destination:
        return destination == "document"
    # Older browsers, and plain-HTTP sites other than localhost, omit Sec-Fetch-*.
    return "text/html" in request.headers.get("accept", "")


class PageNavigationMiddleware(BaseHTTPMiddleware):
    """Give browsers the app when they open a page, even if an API route shares its URL."""

    def __init__(self, app, dist: Path):
        super().__init__(app)
        self.dist = dist

    async def dispatch(self, request: Request, call_next):
        path = request.url.path
        if (
            is_page_navigation(request)
            and path not in BROWSER_API_PATHS
            # Real files, such as a sample CSV, are served as themselves.
            and find_dist_file(self.dist, path.lstrip("/")) is None
        ):
            return FileResponse(self.dist / "index.html", headers=PAGE_HEADERS)

        response = await call_next(request)
        if request.method == "GET":
            # Stops Back/Forward from showing cached JSON in place of a page.
            response.headers.add_vary_header("Accept")
        return response
