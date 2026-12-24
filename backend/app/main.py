import os
from typing import Literal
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
async def solve(request: Request, identity: Literal['name', 'code'] = 'name'):
    chunks = bytearray()
    async for chunk in request.stream():
        chunks.extend(chunk)
        if len(chunks) > 128 * 1024:
            return JSONResponse(status_code=413, content={"error": "輸入超過 128 KiB"})
    try:
        import json
        payload = json.loads(chunks)
        from . import staff
        with database() as db:
            db.execute('BEGIN IMMEDIATE')
            payload, mapping = staff.normalize_schedule(db, payload)
        result = await run_in_threadpool(solve_schedule, payload)
        return staff.remap_result(result, mapping) if identity == 'name' else result
    except (ValueError, UnicodeDecodeError):
        return JSONResponse(status_code=422, content={"error": "排班需求格式或限制不正確，請檢查人員、班別及日期。"})


@app.post("/api/schedules/save")
async def save_schedule(request: Request, identity: Literal['name', 'code'] = 'name'):
    import json
    chunks = bytearray()
    async for chunk in request.stream():
        chunks.extend(chunk)
        if len(chunks) > 128 * 1024:
            return JSONResponse(status_code=413, content={"error": "輸入超過 128 KiB"})
    try:
        payload = json.loads(chunks)
        from . import staff
        with database() as db:
            db.execute('BEGIN IMMEDIATE')
            payload, _ = staff.normalize_schedule(db, payload)
        result = await run_in_threadpool(solve_schedule, payload)
        if result['status'] != 'feasible':
            raise ValueError()
        with database() as db:
            db.execute('INSERT OR REPLACE INTO schedules VALUES (1,?,?)', (json.dumps(payload), json.dumps(result)))
        return {"status": "ok"}
    except (ValueError, UnicodeDecodeError):
        return JSONResponse(status_code=422, content={"error": "僅能保存有效且可行的需求。"})


@app.get("/api/schedules/latest")
def latest_schedule(identity: Literal['name', 'code'] = 'name'):
    import json
    with database() as db:
        from . import staff
        db.execute('BEGIN IMMEDIATE')
        staff.migrate(db)
        row = db.execute('SELECT payload, result FROM schedules WHERE id=1').fetchone()
        if not row:
            return {'payload': None, 'result': None}
        payload, result = json.loads(row['payload']), json.loads(row['result'])
        if identity == 'name':
            mapping = staff.current_aliases(db)
            for w in payload.get('workers', []):
                w['id'] = mapping.get(w['id'], w['id'])
            result = staff.remap_result(result, mapping)
        return {'payload': payload, 'result': result}


@app.get("/tokens.css", include_in_schema=False)
def design_tokens():
    return FileResponse(FRONTEND / "tokens.css", media_type="text/css")

@app.get("/fonts/inter-latin-wght-normal.woff2", include_in_schema=False)
def inter_font():
    return FileResponse(FRONTEND / "fonts/inter-latin-wght-normal.woff2", media_type="font/woff2")

@app.get("/app.css", include_in_schema=False)
def application_styles():
    return FileResponse(FRONTEND / "app.css", media_type="text/css")

@app.get("/schedule-model.js", include_in_schema=False)
def schedule_model():
    return FileResponse(FRONTEND / "schedule-model.js", media_type="text/javascript")

@app.get("/demo.js", include_in_schema=False)
def demo_script():
    return FileResponse(FRONTEND / "demo.js", media_type="text/javascript")

@app.get("/publish.js", include_in_schema=False)
def publish_script():
    return FileResponse(FRONTEND / "publish.js", media_type="text/javascript")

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


from . import staff
from .staff_http import install as install_staff, read_body, BodyTooLarge
install_staff(app)
from .stores_http import install as install_stores
install_stores(app)


@app.get('/api/workspace')
def read_workspace(identity: Literal['name', 'code'] = 'name'):
    with database() as db:
        db.execute('BEGIN IMMEDIATE')
        data, result = staff.migrate(db)
        return staff.present(data, result, identity)


@app.put('/api/workspace')
async def write_workspace(request: Request, identity: Literal['name', 'code'] = 'name'):
    from .workspace import WorkspaceWrite
    try:
        value = WorkspaceWrite.model_validate_json(await read_body(request))
        return await run_in_threadpool(staff.write_workspace, value, request.state.user['username'], identity)
    except BodyTooLarge:
        return JSONResponse(status_code=413, content={'error': '輸入超過 128 KiB'})
    except (ValueError, UnicodeDecodeError, OverflowError):
        return JSONResponse(status_code=422, content={'error': '工作資料格式不正確，請檢查員工、班別、需求與日期。'})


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


from .availability_http import install as install_availability
install_availability(app)

from .publications_http import install as install_publications
install_publications(app)

from .reports_http import install as install_reports
install_reports(app)
from .leave_http import install as install_leave
install_leave(app)
from .attendance_http import install as install_attendance
install_attendance(app)
from .rest_rules_http import install as install_rest_rules
install_rest_rules(app)
from .rest_interval_http import install as install_rest_interval
install_rest_interval(app)
