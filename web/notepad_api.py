"""Isolated routes for /notepad (Goodnotes-style web writing workspace).

- GET /notepad       -> Renders integrated Xyallia shell page (notepad_page.html)
                        so clicking "Notepad" stays inside Xyallia with sidebar,
                        Study Mini Player audio, AI Assistant & Notifications intact.
- GET /notepad/studio -> Serves the isolated web/notepad/index.html canvas studio.
- GET /notepad/{path} -> Serves isolated static assets (CSS/JS/MJS/vendor).
"""
from __future__ import annotations

import re
from pathlib import Path

from aiohttp import web

NOTEPAD_DIR = Path(__file__).parent / "notepad"
_SAFE_SUBPATH_RE = re.compile(r"^[a-zA-Z0-9_./-]+\.(html|css|js|mjs|svg|png|webp|ico)$")


def install_notepad(app: web.Application, owner=None) -> None:
    def _serve_studio_html() -> web.Response:
        index_path = NOTEPAD_DIR / "index.html"
        if not index_path.is_file():
            return web.Response(text="Notepad sandbox not installed.", status=404)
        return web.Response(
            text=index_path.read_text(encoding="utf-8"),
            content_type="text/html",
            headers={
                "X-Content-Type-Options": "nosniff",
                "Cache-Control": "no-cache, no-store, must-revalidate",
            },
        )

    async def handle_notepad_shell(request: web.Request) -> web.Response:
        if owner is not None and hasattr(owner, "_render_private"):
            return await owner._render_private(request, "notepad_page.html")
        return _serve_studio_html()

    async def handle_notepad_studio(_request: web.Request) -> web.Response:
        return _serve_studio_html()

    async def handle_notepad_asset(request: web.Request) -> web.Response:
        rel = request.match_info.get("path", "").lstrip("/")
        if not rel or ".." in rel or not _SAFE_SUBPATH_RE.fullmatch(rel):
            return web.Response(status=404)
        target = (NOTEPAD_DIR / rel).resolve()
        root = NOTEPAD_DIR.resolve()
        if not str(target).startswith(str(root)) or not target.is_file():
            return web.Response(status=404)
        headers = {
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "no-cache, no-store, must-revalidate",
        }
        if target.suffix.lower() == ".mjs":
            return web.Response(
                body=target.read_bytes(),
                content_type="application/javascript",
                headers=headers,
            )
        return web.FileResponse(target, headers=headers)

    app.router.add_get("/notepad", handle_notepad_shell)
    app.router.add_get("/notepad/", handle_notepad_shell)
    app.router.add_get("/notepad/studio", handle_notepad_studio)
    app.router.add_get("/notepad/{path:.+}", handle_notepad_asset)
