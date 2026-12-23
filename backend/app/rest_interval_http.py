"""兩班間隔檢查 HTTP 邊界；沿用 /api/schedules 登入保護。

回應含上一週發布版的他人班次，與發布紀錄一樣只開放排班管理者。
"""
from fastapi import Request
from fastapi.responses import JSONResponse
from . import rest_interval
from .auth import database


def install(app):
    @app.get('/api/schedules/rest-interval-check')
    def rest_interval_check(request: Request):
        if request.state.user['role'] != 'manager':
            return JSONResponse({'error': '需要排班管理者權限。'}, status_code=403)
        try:
            with database() as db:
                db.execute('BEGIN IMMEDIATE')
                return rest_interval.report(db)
        except LookupError as error:
            return JSONResponse({'error': str(error)}, status_code=404)
