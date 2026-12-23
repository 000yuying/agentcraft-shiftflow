"""報假 HTTP 邊界；本人身分來自登入帳號，管理者可查詢全部與下載附件，不能代送或代撤回。"""
from typing import Literal
from urllib.parse import quote
from fastapi import Query, Request
from fastapi.responses import JSONResponse, Response
from . import availability, leave
from .auth import database
from .staff_http import read_body, BodyTooLarge

DAY = r'^\d{4}-\d{2}-\d{2}$'


def install(app):
    def user(request):
        return request.state.user

    def visible(db, request, request_id):
        """員工只看得到自己的申請；他人的申請與不存在一樣回 404，不洩漏存在與否。"""
        row = leave.fetch(db, request_id)
        if user(request)['role'] != 'manager' and row['code'] != availability.own_code(db, user(request)['username']):
            raise leave.LeaveNotFound()
        return row

    async def run(action, request):
        try:
            return await action()
        except BodyTooLarge:
            return JSONResponse({'error': '輸入超過限制'}, status_code=413)
        except leave.LeaveNotFound:
            return JSONResponse({'error': '找不到請假申請。'}, status_code=404)
        except leave.LeaveConflict as error:
            return JSONResponse({'error': str(error)}, status_code=409)
        except PermissionError as error:
            return JSONResponse({'error': str(error)}, status_code=403)
        except TypeError as error:
            return JSONResponse({'error': str(error)}, status_code=415)
        except (ValueError, OverflowError):
            return JSONResponse({'error': '請假日期、假別、時段、說明或附件格式不正確。'}, status_code=422)

    @app.post('/api/leave-requests', status_code=201)
    async def create(request: Request):
        async def action():
            value = leave.LeaveWrite.model_validate_json(await read_body(request))
            with database() as db:
                db.execute('BEGIN IMMEDIATE')
                return JSONResponse(leave.create(db, availability.own_code(db, user(request)['username']), value), status_code=201)
        return await run(action, request)

    @app.get('/api/leave-requests')
    async def listing(request: Request, status: Literal['pending', 'approved', 'rejected', 'withdrawn'] | None = None,
                      code: str | None = Query(default=None, pattern=r'^E-[0-9]{3,6}$'),
                      date_from: str | None = Query(default=None, pattern=DAY), date_to: str | None = Query(default=None, pattern=DAY),
                      limit: int = Query(default=leave.MAX_PAGE, ge=1, le=leave.MAX_PAGE), offset: int = Query(default=0, ge=0)):
        async def action():
            with database() as db:
                db.execute('BEGIN IMMEDIATE')
                if user(request)['role'] != 'manager':
                    own = availability.own_code(db, user(request)['username'])
                    if code not in (None, own):
                        raise PermissionError('僅能查詢本人的請假申請。')
                    return leave.listing(db, own, status, date_from, date_to, limit, offset)
                return leave.listing(db, code, status, date_from, date_to, limit, offset)
        return await run(action, request)

    @app.get('/api/leave-requests/{request_id}')
    async def detail(request_id: int, request: Request):
        async def action():
            with database() as db:
                db.execute('BEGIN IMMEDIATE')
                return leave.present(db, visible(db, request, request_id))
        return await run(action, request)

    @app.post('/api/leave-requests/{request_id}/withdraw')
    async def withdraw(request_id: int, request: Request):
        async def action():
            with database() as db:
                db.execute('BEGIN IMMEDIATE')
                row = visible(db, request, request_id)
                if row['code'] != availability.own_code(db, user(request)['username']):
                    raise PermissionError('僅本人可撤回請假申請。')
                return leave.withdraw(db, request_id)
        return await run(action, request)

    @app.post('/api/leave-requests/{request_id}/attachments', status_code=201)
    async def upload(request_id: int, request: Request, filename: str = Query(min_length=1, max_length=120)):
        async def action():
            if any(c in '/\\' or ord(c) < 32 or ord(c) == 127 for c in filename):
                raise ValueError()
            content_type = request.headers.get('content-type', '').split(';')[0].strip().lower()
            declared = request.headers.get('content-length', '')
            if declared.isdecimal() and int(declared) > leave.MAX_ATTACHMENT:
                raise BodyTooLarge()
            data = bytearray()
            async for chunk in request.stream():
                data.extend(chunk)
                if len(data) > leave.MAX_ATTACHMENT:
                    raise BodyTooLarge()
            with database() as db:
                db.execute('BEGIN IMMEDIATE')
                row = visible(db, request, request_id)
                if row['code'] != availability.own_code(db, user(request)['username']):
                    raise PermissionError('僅本人可補附件。')
                return JSONResponse(leave.add_attachment(db, request_id, filename, content_type, bytes(data)), status_code=201)
        return await run(action, request)

    @app.get('/api/leave-requests/{request_id}/attachments/{attachment_id}')
    async def download(request_id: int, attachment_id: int, request: Request):
        async def action():
            with database() as db:
                db.execute('BEGIN IMMEDIATE')
                visible(db, request, request_id)
                row = leave.read_attachment(db, request_id, attachment_id)
            # 一律以下載處理並禁止瀏覽器猜測類型，避免附件在站內被當網頁執行。
            return Response(row['data'], media_type=row['content_type'], headers={
                'Content-Disposition': "attachment; filename*=UTF-8''" + quote(row['filename']),
                'X-Content-Type-Options': 'nosniff'})
        return await run(action, request)
