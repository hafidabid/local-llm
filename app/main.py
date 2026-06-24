from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, HTMLResponse

from app.config import APP_NAME, BASE_DIR, MODELS
from app.controllers import router
from app.helpers import logger
from app import model_manager
from app import db


app = FastAPI(title=APP_NAME)
app.include_router(router)


# --------------------------------------------------------------------------
# Serve the built React SPA (ui/dist) when present, else a placeholder.
# Registered AFTER the API router so /api, /v1, /ws, /health take precedence.
# --------------------------------------------------------------------------

UI_DIST = BASE_DIR / "ui" / "dist"
_API_PREFIXES = ("api/", "v1/", "ws/", "health", "docs", "redoc", "openapi")

_PLACEHOLDER = (
    "<!doctype html><html><head><title>Local MLX LLM API</title></head>"
    "<body style='font-family:system-ui;max-width:720px;margin:40px auto'>"
    "<h1>Local MLX LLM API</h1><p>Backend is running. Build the UI with "
    "<code>cd ui &amp;&amp; npm install &amp;&amp; npm run build</code> to serve it here, "
    "or run <code>npm run dev</code> for the dev server.</p>"
    "<ul><li><code>GET /health</code></li><li><code>GET /api/models</code></li>"
    "<li><code>GET /api/system/metrics</code></li></ul></body></html>"
)


@app.get("/{full_path:path}", include_in_schema=False)
def spa(full_path: str):
    """Serve static SPA files and fall back to index.html for client routes."""
    if UI_DIST.is_dir():
        candidate = (UI_DIST / full_path).resolve()
        # path-traversal guard + serve real files (assets, favicon, ...)
        if UI_DIST in candidate.parents and candidate.is_file():
            return FileResponse(candidate)
        # unknown API paths must 404, not return index.html
        if any(full_path.startswith(p) for p in _API_PREFIXES):
            raise HTTPException(status_code=404)
        index = UI_DIST / "index.html"
        if index.is_file():
            return FileResponse(index)
    if full_path and any(full_path.startswith(p) for p in _API_PREFIXES):
        raise HTTPException(status_code=404)
    return HTMLResponse(_PLACEHOLDER)


@app.on_event("startup")
def startup_event():
    # Bootstrap the SQLite store (creates data/app.db + schema idempotently).
    db.init_db()
    logger.info("Database initialized at %s", db.config.DB_PATH)

    # Validate the declarative registry early — a malformed registry is a
    # programming error and should surface immediately.
    model_manager.validate_registry(MODELS)

    # Download any missing models. Offline / unreachable models are skipped
    # with a WARNING; startup never fails.
    statuses = model_manager.provision_models(MODELS, logger=logger)
    logger.info("Model provisioning complete: %s", statuses)

    # Lazily activate the default chat model if it is available locally.
    default = model_manager.default_chat_model(MODELS)
    if model_manager.is_downloaded(default):
        try:
            model_manager.get_manager().set_active(default)
            logger.info("Active model set to %s", default["id"])
        except Exception:
            logger.exception("Failed to load default model %s", default["id"])
    else:
        logger.warning(
            "Default model %s not available locally; it will load on first use.",
            default["id"],
        )
