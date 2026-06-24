from fastapi import FastAPI

from app.config import APP_NAME, MODELS
from app.controllers import router
from app.helpers import logger
from app import model_manager
from app import db


app = FastAPI(title=APP_NAME)
app.include_router(router)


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
