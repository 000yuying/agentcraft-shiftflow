"""多店總覽 HTTP 邊界；登入由共用中介層處理，門市授權在服務層判斷。"""
from fastapi import Request
from fastapi.responses import JSONResponse
from . import publications, stores
from .auth import database


def execute(user, week_start, store_id=None):
    try:
        week = publications.week_key(week_start) if week_start is not None else stores.next_week()
        with database() as db:
            db.execute('BEGIN IMMEDIATE')
            return stores.overview(db, user, week, store_id)
    except stores.Forbidden as error:
        return JSONResponse({'error': str(error)}, status_code=403)
    except LookupError:
        return JSONResponse({'error': '找不到紀錄。'}, status_code=404)
    except (ValueError, OverflowError):
        return JSONResponse({'error': '查詢週格式不正確。'}, status_code=422)


def install(app):
    @app.get('/api/stores/overview')
    def get_overview(request: Request, week_start: str | None = None):
        return execute(request.state.user, week_start)

    @app.get('/api/stores/{store_id}/overview')
    def get_store_overview(store_id: str, request: Request, week_start: str | None = None):
        return execute(request.state.user, week_start, store_id)
