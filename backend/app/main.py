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


from pathlib import Path
from fastapi import Request
from fastapi.responses import FileResponse
from starlette.concurrency import run_in_threadpool
from .scheduling import solve_schedule
FRONTEND = Path(__file__).resolve().parents[2] / "frontend"

@app.get("/", include_in_schema=False)
def scheduling_page():
    return FileResponse(FRONTEND / "index.html")

@app.get("/app.js", include_in_schema=False)
def scheduling_script():
    return FileResponse(FRONTEND / "app.js", media_type="text/javascript")

@app.get("/vue.js", include_in_schema=False)
def vue_script():
    return FileResponse(FRONTEND / "node_modules/vue/dist/vue.esm-browser.prod.js", media_type="text/javascript")

@app.post("/api/schedules/solve")
async def solve(request: Request):
    origin = request.headers.get("origin")
    if origin and origin != f"{request.url.scheme}://{request.url.netloc}":
        return JSONResponse(status_code=403, content={"error": "僅允許同來源操作"})
    chunks = bytearray()
    async for chunk in request.stream():
        chunks.extend(chunk)
        if len(chunks) > 128 * 1024:
            return JSONResponse(status_code=413, content={"error": "輸入超過 128 KiB"})
    try:
        import json
        payload = json.loads(chunks)
        return await run_in_threadpool(solve_schedule, payload)
    except (ValueError, UnicodeDecodeError):
        return JSONResponse(status_code=422, content={"error": "排班需求格式或限制不正確，請檢查人員、班別及日期。"})
