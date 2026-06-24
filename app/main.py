from fastapi import FastAPI

from app.config import APP_NAME
from app.controllers import router
from app.helpers import ensure_model_downloaded, load_model_once


app = FastAPI(title=APP_NAME)
app.include_router(router)


@app.on_event("startup")
def startup_event():
    ensure_model_downloaded()
    load_model_once()
