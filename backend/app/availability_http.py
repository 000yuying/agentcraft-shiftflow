"""報班 HTTP 邊界；本人身分來自登入帳號，管理者僅設定及查詢。"""
from datetime import date
from fastapi import Request
from fastapi.responses import JSONResponse
from . import availability, staff
from .auth import database
from .staff_http import read_body, BodyTooLarge


def install(app):
    async def execute(request, week_start, action):
        try:
            week = date.fromisoformat(week_start)
            if week.isoformat() != week_start:
                raise ValueError()
            availability.validate_week(week)
            user = request.state.user
            if action in ('configure', 'all') and user['role'] != 'manager':
                raise PermissionError('需要排班管理者權限。')
            value = None
            if action in ('configure', 'save'):
                model = availability.AvailabilityWindow if action == 'configure' else availability.AvailabilityWrite
                value = model.model_validate_json(await read_body(request))
            with database() as db:
                db.execute('BEGIN IMMEDIATE')
                if action == 'configure':
                    return availability.configure(db, week, value)
                info = availability.window(db, week)
                if action == 'window':
                    return info
                if action == 'all':
                    staff.migrate(db)
                    return {**info, 'items': [availability.read(db, week, w['code']) for w in staff.records(db)]}
                code = availability.own_code(db, user['username'])
                if action == 'save':
                    return availability.save(db, week, code, value)
                return {**info, **availability.read(db, week, code)}
        except BodyTooLarge:
            return JSONResponse({'error': '輸入超過 128 KiB'}, status_code=413)
        except PermissionError as error:
            return JSONResponse({'error': str(error)}, status_code=403)
        except (ValueError, OverflowError):
            return JSONResponse({'error': '報班週、截止時間或可上班時段格式不正確。'}, status_code=422)

    @app.get('/api/availability/windows/current')
    async def get_current_window(request: Request):
        with database() as db:
            return availability.current_window(db)

    @app.get('/api/availability/{week_start}/window')
    async def get_window(week_start: str, request: Request):
        return await execute(request, week_start, 'window')

    @app.put('/api/availability/{week_start}/window')
    async def put_window(week_start: str, request: Request):
        return await execute(request, week_start, 'configure')

    @app.get('/api/availability/{week_start}/me')
    async def get_own(week_start: str, request: Request):
        return await execute(request, week_start, 'own')

    @app.put('/api/availability/{week_start}/me')
    async def put_own(week_start: str, request: Request):
        return await execute(request, week_start, 'save')

    @app.get('/api/availability/{week_start}')
    async def get_all(week_start: str, request: Request):
        return await execute(request, week_start, 'all')
