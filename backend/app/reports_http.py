"""工時與薪資預估 HTTP 邊界；登入、同來源、CSRF、manager 權限與寫入限流由 auth_http 中介層處理。"""
from fastapi import Request
from fastapi.responses import JSONResponse, Response
from starlette.concurrency import run_in_threadpool
from . import reports, reports_export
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

    def export(value=None):
        with database() as db:
            db.execute('BEGIN IMMEDIATE')
            # 同一交易內讀取，工時與薪資來自同一份班表。
            pay = None if value is None else reports.pay_estimate(db, value)
            report = reports.hours(db)
        return Response(reports_export.render(report, pay), media_type='text/csv; charset=utf-8',
                        headers={'Content-Disposition': reports_export.disposition(report, value is not None),
                                 'X-Content-Type-Options': 'nosniff'})

    async def with_rates(request, action):
        try:
            value = reports.PayEstimateRequest.model_validate_json(await read_body(request))
            return await run_in_threadpool(action, value)
        except BodyTooLarge:
            return JSONResponse({'error': '輸入超過 128 KiB'}, status_code=413)
        except (ValueError, UnicodeDecodeError):
            return JSONResponse({'error': '時薪須為 1 至 100000 的整數，且員工編號須在目前班表中。'}, status_code=422)

    def rejected_query():
        # 匯出期間固定為目前班表週；不可默默忽略期間或門市參數，讓使用者誤以為已套用。
        return JSONResponse({'error': '匯出只支援目前班表週，不接受期間或門市等參數。'}, status_code=422)

    @app.get('/api/reports/hours/export')
    def export_hours(request: Request):
        return rejected_query() if request.query_params else export()

    @app.post('/api/reports/pay-estimate')
    async def pay_estimate(request: Request):
        return await with_rates(request, estimate)

    @app.post('/api/reports/pay-estimate/export')
    async def export_pay(request: Request):
        return rejected_query() if request.query_params else await with_rates(request, export)
