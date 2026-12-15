"""員工 HTTP 契約；沿用既有登入、同來源、CSRF 與管理者權限。"""
import json
from typing import Literal
from fastapi import Request, Query
from fastapi.responses import JSONResponse
from .auth import database
from . import staff


class BodyTooLarge(ValueError):
    pass


async def read_body(request):
    chunks = bytearray()
    async for chunk in request.stream():
        chunks.extend(chunk)
        if len(chunks) > 128 * 1024:
            raise BodyTooLarge()
    return chunks


def install(app):
    @app.get('/api/staff/options')
    def options():
        with database() as db:
            db.execute('BEGIN IMMEDIATE')
            staff.migrate(db)
            stores = sorted({s for w in staff.records(db) for s in w['available_stores']})
        return {'roles': staff.ROLES, 'employment_types': ['正職', '兼職', '工讀'],
                'stores': stores, 'skills': staff.SKILLS, 'skill_levels': staff.LEVELS}

    @app.get('/api/staff')
    def listing(q: str = Query(default='', max_length=120), employment_type: Literal['正職', '兼職', '工讀'] | None = None,
                account_status: Literal['unlinked', 'invited', 'active', 'disabled'] | None = None):
        with database() as db:
            db.execute('BEGIN IMMEDIATE')
            staff.migrate(db)
            values = staff.records(db)
        values = [v for v in values if (not employment_type or v['employment_type'] == employment_type)
                  and (not account_status or v['account_status'] == account_status)
                  and (not q or q.casefold() in v['name'].casefold() or q.casefold() in v['code'].casefold()
                       or (len(q) == 3 and q.isdecimal() and ''.join(c for c in (v['phone'] or '') if c.isdecimal()).endswith(q)))]
        return {'items': values, 'total': len(values)}

    @app.get('/api/staff/{code}/history')
    def history(code: str):
        with database() as db:
            db.execute('BEGIN IMMEDIATE')
            staff.migrate(db)
            if not db.execute('SELECT 1 FROM staff WHERE code=?', (code,)).fetchone():
                return JSONResponse({'error': '找不到員工。'}, status_code=404)
            items = [dict(r) for r in db.execute('SELECT * FROM staff_history WHERE code=? ORDER BY id DESC', (code,))]
            for item in items:
                item['fields'] = json.loads(item['fields'])
                item['changes'] = json.loads(item['changes'])
            return {'items': items}

    @app.get('/api/staff/{code}')
    def detail(code: str):
        with database() as db:
            db.execute('BEGIN IMMEDIATE')
            staff.migrate(db)
            row = db.execute('SELECT data FROM staff WHERE code=?', (code,)).fetchone()
        return json.loads(row['data']) if row else JSONResponse({'error': '找不到員工。'}, status_code=404)

    async def write(request, code=None):
        try:
            value = staff.StaffInput.model_validate_json(await read_body(request))
            with database() as db:
                db.execute('BEGIN IMMEDIATE')
                result = staff.update_staff(db, value, code, request.state.user['username'])
            return JSONResponse(result, status_code=200 if code else 201)
        except BodyTooLarge:
            return JSONResponse({'error': '輸入超過 128 KiB'}, status_code=413)
        except LookupError:
            return JSONResponse({'error': '找不到員工。'}, status_code=404)
        except staff.AccountDisableError as error:
            return JSONResponse({'error': str(error)}, status_code=422)
        except ValueError:
            return JSONResponse({'error': '員工資料格式、編號或班別不正確。'}, status_code=422)

    @app.post('/api/staff')
    async def create(request: Request):
        return await write(request)

    @app.put('/api/staff/{code}')
    async def replace(code: str, request: Request):
        return await write(request, code)
