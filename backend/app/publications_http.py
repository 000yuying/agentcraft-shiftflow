"""發布及通知 HTTP 授權；同步 SQLite 工作在框架執行緒內完成。"""
from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool
from . import publications as service
from . import staff
from .auth import database
from .availability import own_code
from .staff_http import read_body, BodyTooLarge


def execute(user, action, week_start=None, source=None, version=None, value=None, notification_id=None):
    try:
        if action not in ('notifications', 'read', 'own') and user['role'] != 'manager':
            raise PermissionError('需要排班管理者權限。')
        if action == 'draft' and source not in ('workspace', 'saved'):
            raise ValueError()
        if action == 'detail':
            version = int(version)
            if version < 1:
                raise ValueError()
        if action == 'read':
            notification_id = int(notification_id)
            if notification_id < 1:
                raise ValueError()
        week = service.week_key(week_start) if week_start else None
        with database() as db:
            db.execute('BEGIN IMMEDIATE')
            if action in ('notifications', 'read', 'own'):
                code = own_code(db, user['username'])
                person = next(p for p in staff.records(db) if p['code'] == code)
                if not person['active'] or person['account_status'] != 'active':
                    raise PermissionError('員工或帳號連結尚未啟用。')
                if action == 'own':
                    return service.own_publication(db, week, code)
                return service.notifications(db, user['username'], code, notification_id)
            if action == 'draft':
                return service.draft(db, week, source)
            if action == 'publish':
                return service.publish(db, week, value, user['username'])
            if action == 'detail':
                return service.publication(db, week, version)
            versions = db.execute('SELECT version FROM publications WHERE week_start=? ORDER BY version DESC', (week.isoformat(),)).fetchall()
            return {'items': [service.publication(db, week, r['version']) for r in versions]}
    except PermissionError as error:
        return JSONResponse({'error': str(error)}, status_code=403)
    except service.Conflict as error:
        return JSONResponse({'error': str(error)}, status_code=409)
    except LookupError:
        return JSONResponse({'error': '找不到紀錄。'}, status_code=404)
    except (ValueError, OverflowError):
        return JSONResponse({'error': '發布週或輸入格式不正確。'}, status_code=422)


def install(app):
    @app.get('/api/publications/{week_start}/mine')
    def get_own_publication(week_start: str, request: Request):
        return execute(request.state.user, 'own', week_start)

    @app.get('/api/publications/{week_start}/draft')
    def get_draft(week_start: str, source: str, request: Request):
        return execute(request.state.user, 'draft', week_start, source)

    @app.post('/api/publications/{week_start}')
    async def post_publication(week_start: str, request: Request):
        if request.state.user['role'] != 'manager':
            return JSONResponse({'error': '需要排班管理者權限。'}, status_code=403)
        try:
            value = service.PublishWrite.model_validate_json(await read_body(request))
        except BodyTooLarge:
            return JSONResponse({'error': '輸入超過 128 KiB'}, status_code=413)
        except ValueError:
            return JSONResponse({'error': '發布輸入格式不正確。'}, status_code=422)
        return await run_in_threadpool(execute, request.state.user, 'publish', week_start, value=value)

    @app.get('/api/publications/{week_start}')
    def get_versions(week_start: str, request: Request):
        return execute(request.state.user, 'list', week_start)

    @app.get('/api/publications/{week_start}/versions/{version}')
    def get_version(week_start: str, version: str, request: Request):
        return execute(request.state.user, 'detail', week_start, version=version)

    @app.get('/api/notifications')
    def get_notifications(request: Request):
        return execute(request.state.user, 'notifications')

    @app.put('/api/notifications/{notification_id}/read')
    def read_notification(notification_id: str, request: Request):
        return execute(request.state.user, 'read', notification_id=notification_id)
