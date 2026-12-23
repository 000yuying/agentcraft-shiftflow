"""打卡 HTTP 邊界；身分來自登入帳號，管理者另可查單日比對。"""
from datetime import date, timedelta
from fastapi import Query, Request
from fastapi.responses import JSONResponse
from . import attendance, staff
from .auth import database
from .availability import own_code
from .staff_http import read_body, BodyTooLarge


def parse_day(text):
    day = date.fromisoformat(text)
    if day.isoformat() != text:
        raise ValueError()
    return day


def install(app):
    def own(db, user):
        code = own_code(db, user['username'])
        if not next(w for w in staff.records(db) if w['code'] == code)['active']:
            raise PermissionError('員工已停用，無法打卡。')
        return code

    @app.post('/api/attendance/punch', status_code=201)
    async def post_punch(request: Request):
        try:
            key = request.headers.get('idempotency-key')
            if key is not None and not attendance.REQUEST_KEY.fullmatch(key):
                return JSONResponse({'error': '打卡識別碼格式不正確。'}, status_code=422)
            value = attendance.PunchWrite.model_validate_json(await read_body(request))
            with database() as db:
                db.execute('BEGIN IMMEDIATE')
                code = own(db, request.state.user)
                punch_id = attendance.punch(db, code, value, key)
                row = db.execute('SELECT * FROM punches WHERE id=?', (punch_id,)).fetchone()
                row_in = row if row['kind'] == 'in' else db.execute('SELECT * FROM punches WHERE id=?', (row['pair_id'],)).fetchone()
                # 重送上班請求時可能已下班，一併帶出目前的下班紀錄。
                row_out = db.execute('SELECT * FROM punches WHERE pair_id=?', (row_in['id'],)).fetchone()
                return attendance.evaluate(row_in, row_out, attendance.now())
        except BodyTooLarge:
            return JSONResponse({'error': '輸入超過 128 KiB'}, status_code=413)
        except PermissionError as error:
            return JSONResponse({'error': str(error)}, status_code=403)
        except attendance.Conflict as error:
            return JSONResponse({'error': str(error)}, status_code=409)
        except ValueError as error:
            message = str(error)
            fixed = message if message in ('打卡時間不可晚於目前時間。', '離線打卡超過可補傳的時間。', '打卡時間不可早於上一筆紀錄。', '下班時間必須晚於上班時間。') else '打卡種類或時間格式不正確。'
            return JSONResponse({'error': fixed}, status_code=422)

    @app.get('/api/attendance/me')
    async def get_me(request: Request, from_: str | None = Query(default=None, alias='from'), to: str | None = None):
        try:
            today = attendance.now().astimezone(attendance.TAIPEI).date()
            last = parse_day(to) if to else today
            first = parse_day(from_) if from_ else last - timedelta(days=13)
            if first > last or (last - first).days >= attendance.MAX_RANGE_DAYS:
                raise ValueError()
            with database() as db:
                db.execute('BEGIN IMMEDIATE')
                return attendance.me(db, own(db, request.state.user), first, last)
        except PermissionError as error:
            return JSONResponse({'error': str(error)}, status_code=403)
        except (ValueError, OverflowError):
            return JSONResponse({'error': '日期格式或範圍不正確。'}, status_code=422)

    @app.get('/api/attendance')
    async def get_daily(request: Request, date_: str | None = Query(default=None, alias='date')):
        if request.state.user['role'] != 'manager':
            return JSONResponse({'error': '需要排班管理者權限。'}, status_code=403)
        try:
            day = parse_day(date_) if date_ else attendance.now().astimezone(attendance.TAIPEI).date()
            with database() as db:
                db.execute('BEGIN IMMEDIATE')
                return attendance.daily(db, day)
        except (ValueError, OverflowError):
            return JSONResponse({'error': '日期格式不正確。'}, status_code=422)
