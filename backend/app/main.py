import os
from fastapi import FastAPI
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from .database import ScheduleRun, engine

app = FastAPI(title="ShiftFlow 初始化介面", version="0.1.0", docs_url=None, redoc_url=None, openapi_url=None)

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
from .auth_http import install
from .auth import database
install(app, FRONTEND)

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


@app.post("/api/schedules/save")
async def save_schedule(request: Request):
    import json
    chunks = bytearray()
    async for chunk in request.stream():
        chunks.extend(chunk)
        if len(chunks) > 128 * 1024:
            return JSONResponse(status_code=413, content={"error": "輸入超過 128 KiB"})
    try:
        payload = json.loads(chunks)
        result = await run_in_threadpool(solve_schedule, payload)
        if result['status'] != 'feasible':
            raise ValueError()
        with database() as db:
            db.execute('INSERT OR REPLACE INTO schedules VALUES (1,?,?)', (json.dumps(payload), json.dumps(result)))
        return {"status": "ok"}
    except (ValueError, UnicodeDecodeError):
        return JSONResponse(status_code=422, content={"error": "僅能保存有效且可行的需求。"})


@app.get("/api/schedules/latest")
def latest_schedule():
    import json
    with database() as db:
        row = db.execute('SELECT payload, result FROM schedules WHERE id=1').fetchone()
        return {"payload": json.loads(row['payload']), "result": json.loads(row['result'])} if row else {"payload": None, "result": None}


@app.get("/tokens.css", include_in_schema=False)
def design_tokens():
    return FileResponse(FRONTEND / "tokens.css", media_type="text/css")

@app.get("/app.css", include_in_schema=False)
def application_styles():
    return FileResponse(FRONTEND / "app.css", media_type="text/css")

@app.get("/schedule-model.js", include_in_schema=False)
def schedule_model():
    return FileResponse(FRONTEND / "schedule-model.js", media_type="text/javascript")

@app.get("/demo.js", include_in_schema=False)
def demo_script():
    return FileResponse(FRONTEND / "demo.js", media_type="text/javascript")

@app.get("/theme.js", include_in_schema=False)
def theme_script():
    return FileResponse(FRONTEND / "theme.js", media_type="text/javascript")


# 文件與靜態資產只在非正式環境註冊，不提供 CDN 備援。
if os.environ.get("SHIFTFLOW_ENV", "development").strip().lower() != "production":
    from fastapi.openapi.docs import get_swagger_ui_html
    from fastapi.staticfiles import StaticFiles
    app.mount("/docs/assets", StaticFiles(directory=Path(__file__).resolve().parents[1] / "static/swagger-ui"), name="swagger-assets")

    @app.get("/openapi.json", include_in_schema=False)
    def openapi_contract():
        return FileResponse(Path(__file__).resolve().parents[1] / "contracts/openapi.json", media_type="application/json")

    @app.get("/docs", include_in_schema=False)
    def swagger_docs():
        return get_swagger_ui_html(
            openapi_url="/openapi.json", title="ShiftFlow API 文件",
            swagger_js_url="/docs/assets/swagger-ui-bundle.js",
            swagger_css_url="/docs/assets/swagger-ui.css",
            swagger_favicon_url="/docs/assets/favicon-32x32.png",
            swagger_ui_parameters={"validatorUrl": None},
        )


@app.get('/api/workspace')
def read_workspace():
    import json
    with database() as db:
        row = db.execute('SELECT data, result FROM workspace WHERE id=1').fetchone()
    return {'workspace': json.loads(row['data']), 'result': json.loads(row['result']) if row['result'] else None} if row else {'workspace': None, 'result': None}


@app.put('/api/workspace')
async def write_workspace(request: Request):
    import json
    from .workspace import WorkspaceWrite
    chunks = bytearray()
    async for chunk in request.stream():
        chunks.extend(chunk)
        if len(chunks) > 128 * 1024:
            return JSONResponse(status_code=413, content={'error': '輸入超過 128 KiB'})
    try:
        value = WorkspaceWrite.model_validate_json(chunks)
        workspace = value.workspace.model_dump()
        result = await run_in_threadpool(solve_schedule, value.workspace.payload()) if value.generate else None
    except (ValueError, UnicodeDecodeError, OverflowError):
        return JSONResponse(status_code=422, content={'error': '工作資料格式不正確，請檢查員工、班別、需求與日期。'})
    with database() as db:
        db.execute('INSERT OR REPLACE INTO workspace VALUES (1,?,?)',
                   (json.dumps(workspace), json.dumps(result) if result else None))
    return {'workspace': workspace, 'result': result}


# 只為瀏覽器的非 API 404 提供頁面，保留框架原有 JSON 錯誤契約。
from starlette.exceptions import HTTPException as StarletteHTTPException
from fastapi.exception_handlers import http_exception_handler


@app.exception_handler(StarletteHTTPException)
async def browser_not_found(request: Request, exc: StarletteHTTPException):
    path = request.url.path
    if (exc.status_code == 404 and "text/html" in request.headers.get("accept", "").lower()
            and path != "/api" and not path.startswith("/api/")):
        return FileResponse(FRONTEND / "404.html", status_code=404, media_type="text/html")
    return await http_exception_handler(request, exc)
