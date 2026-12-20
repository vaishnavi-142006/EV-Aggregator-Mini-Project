"""Render entry point. Keep local development and backend source unchanged."""
import json
import os
from pathlib import Path
from urllib.parse import urlsplit

from fastapi import HTTPException, Request
from fastapi.responses import FileResponse
from starlette.staticfiles import StaticFiles

origin = (os.getenv("FRONTEND_URL") or os.getenv("RENDER_EXTERNAL_URL", "")).rstrip("/")
url = urlsplit(origin)
if url.scheme != "https" or not url.hostname or url.path or url.query or url.fragment or url.username:
    raise RuntimeError("Set FRONTEND_URL to the public HTTPS address without a path.")
os.environ["FRONTEND_URL"] = origin
os.environ["BACKEND_CORS_ORIGINS"] = json.dumps([origin])
if not os.getenv("DIRECT_URL", "").startswith(("postgres://", "postgresql://", "postgresql+pg8000://")):
    raise RuntimeError("Set DIRECT_URL to the private Supabase PostgreSQL connection URI.")
if Path("/etc/secrets/supabase-ca.crt").is_file():
    os.environ.setdefault("DB_SSL_CA_FILE", "/etc/secrets/supabase-ca.crt")

from app.main import app, root  # configure settings before importing FastAPI

site = Path(__file__).resolve().parent.parent / "site"
static = StaticFiles(directory=site)
# Keep all API routes, including /health and /api/v1/status.
app.router.routes[:] = [r for r in app.router.routes if getattr(r, "endpoint", None) is not root]

@app.api_route("/{path:path}", methods=["GET", "HEAD"], include_in_schema=False)
async def website(path: str, request: Request):
    first = path.split("/", 1)[0]
    if first in {"api", "ws"} or ".." in path.split("/") or "\\" in path:
        raise HTTPException(404)
    if first == "assets" or first == ".well-known" or "." in path.rsplit("/", 1)[-1]:
        response = await static.get_response(path, request.scope)
        if path == "manifest.webmanifest":
            response.headers["Content-Type"] = "application/manifest+json"
        if first != "assets":
            response.headers["Cache-Control"] = "no-cache"
        return response
    return FileResponse(site / "index.html", headers={"Cache-Control": "no-cache"})
