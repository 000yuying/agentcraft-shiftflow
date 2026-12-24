"""假別規則與特休 HTTP 邊界；唯讀。規則表登入即可看，員工特休（含到職日）限管理者。"""
import json
from datetime import date
from fastapi import Request
from fastapi.responses import JSONResponse
from . import leave_rules, staff
from .auth import database


def _on(value):
    if value is None:
        return leave_rules.today()
    day = date.fromisoformat(value)
    if day.isoformat() != value or not 1900 <= day.year <= 2199:
        raise ValueError()
    return day


def install(app):
    def guarded(request, on, code=None):
        if request.state.user['role'] != 'manager':
            return JSONResponse({'error': '需要排班管理者權限。'}, status_code=403)
        try:
            day = _on(on)
        except ValueError:
            return JSONResponse({'error': '查詢日期須為 YYYY-MM-DD。'}, status_code=422)
        with database() as db:
            db.execute('BEGIN IMMEDIATE')
            staff.migrate(db)
            if code is None:
                items = [leave_rules.annual_leave(w, day) for w in staff.records(db)]
                return {'on': day.isoformat(), 'method': 'anniversary', 'items': items, 'total': len(items)}
            row = db.execute('SELECT data FROM staff WHERE code=?', (code,)).fetchone()
        if not row:
            return JSONResponse({'error': '找不到員工。'}, status_code=404)
        return leave_rules.annual_leave(json.loads(row['data']), day)

    @app.get('/api/leave-rules')
    def rules():
        return leave_rules.catalog()

    @app.get('/api/leave-rules/annual-leave')
    def annual_leave_list(request: Request, on: str | None = None):
        return guarded(request, on)

    @app.get('/api/leave-rules/annual-leave/{code}')
    def annual_leave_detail(code: str, request: Request, on: str | None = None):
        return guarded(request, on, code)
