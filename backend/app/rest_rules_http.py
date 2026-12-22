"""七休一檢查 HTTP 邊界；路徑在 /api/schedules 下，沿用既有登入保護（檢視者可讀）。"""
from fastapi.responses import JSONResponse
from . import rest_rules
from .auth import database


def install(app):
    @app.get('/api/schedules/rest-check')
    def rest_check():
        try:
            with database() as db:
                db.execute('BEGIN IMMEDIATE')
                return rest_rules.report(db)
        except LookupError as error:
            return JSONResponse({'error': str(error)}, status_code=404)
