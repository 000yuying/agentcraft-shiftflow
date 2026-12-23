"""工時與薪資預估 HTTP 邊界；登入、同來源、CSRF、manager 權限與寫入限流由 auth_http 中介層處理。"""
from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool
from . import reports
from .auth import database
from .staff_http import read_body, BodyTooLarge


def install(app):
    @app.get('/api/reports/hours')
    def hours_report():
        with database() as db:
            db.execute('BEGIN IMMEDIATE')
            return reports.hours(db)

    def estimate(value):
        with database() as db:
            db.execute('BEGIN IMMEDIATE')
            return reports.pay_estimate(db, value)

    @app.post('/api/reports/pay-estimate')
    async def pay_estimate(request: Request):
        try:
            value = reports.PayEstimateRequest.model_validate_json(await read_body(request))
            return await run_in_threadpool(estimate, value)
        except BodyTooLarge:
            return JSONResponse({'error': '輸入超過 128 KiB'}, status_code=413)
        except (ValueError, UnicodeDecodeError):
            return JSONResponse({'error': '時薪須為 1 至 100000 的整數，且員工編號須在目前班表中。'}, status_code=422)
