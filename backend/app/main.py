from fastapi import FastAPI
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from .database import ScheduleRun, engine

app = FastAPI(title="ShiftFlow 初始化介面", version="0.1.0")

@app.get("/health")
def health():
    return {"status": "ok"}

@app.get("/ready")
def ready():
    try:
        with engine().connect() as connection:
            connection.execute(select(ScheduleRun.id).limit(1))
        return {"status": "ok"}
    except (SQLAlchemyError, KeyError):
        return JSONResponse(status_code=503, content={"status": "unavailable"})
