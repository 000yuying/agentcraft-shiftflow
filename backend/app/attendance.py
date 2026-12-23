"""員工打卡：上下班紀錄與班表比對（遲到、早退）。

白話說明：員工在手機按「上班」「下班」，系統記下時間，並與班表上自己當天的班別比對。
遲到、早退不在寫入時存死，而是讀取時依「打卡當下對應的班別」重新計算，所以規則數字
（見下方常數）調整後，歷史紀錄的判定會一起更新。時區固定為臺灣（UTC+8，無日光節約時間）。
班表來源集中在 `shifts_for`；SHIFT-S030（發布班表）合併後只需改這個函式。
"""
import json
import re
from datetime import date, datetime, time, timedelta, timezone
from typing import Literal
from pydantic import AwareDatetime
from .workspace import Record
from . import staff

TAIPEI = timezone(timedelta(hours=8))
# 以下數字工單與設計稿皆未規定，為暫定值，已列入待決定事項。
GRACE_MINUTES = 0            # 上班超過班別開始幾分鐘才算遲到；設計稿「07:06 遲到 6 分」故暫為 0
EARLY_WINDOW_MINUTES = 180   # 班別開始前多久起可以打上班卡
MAX_OFFLINE_HOURS = 24       # 離線補傳的 client_time 最多可早於伺服器時間多久
FUTURE_SKEW_MINUTES = 5      # client_time 可晚於伺服器時間的時鐘誤差
MAX_RANGE_DAYS = 62
TIME_RANGE = re.compile(r'^(\d{2}):(\d{2})\s*[–\-]\s*(\d{2}):(\d{2})$')
REQUEST_KEY = re.compile(r'^[A-Za-z0-9._-]{8,128}$')  # Idempotency-Key 格式，UUID 可直接使用


class Conflict(ValueError):
    """打卡順序不合法（重複上班、沒有上班就下班），或同一識別碼的內容不同。"""


class PunchWrite(Record):
    kind: Literal['in', 'out']
    client_time: AwareDatetime | None = None


def now():
    return datetime.now(timezone.utc)


def _minute(value):
    return value.replace(second=0, microsecond=0)


def _iso(value):
    return value.astimezone(TAIPEI).isoformat() if value else None


def parse_range(text):
    """班別時間文字轉為（開始, 結束）；該欄位是自由文字，格式或時分超出範圍時回傳 None。"""
    m = TIME_RANGE.match(text.strip())
    if not m:
        return None
    h1, m1, h2, m2 = map(int, m.groups())
    try:
        return time(h1, m1), time(h2, m2)
    except ValueError:
        return None


def shifts_for(db, code, day):
    """某員工在臺灣日期 day 的班別清單（依開始時間排序）；時間無法解析的班別不可比對，略過。

    目前讀工作區最新排班結果（尚未區分草稿與發布，等 SHIFT-S030）。
    """
    row = db.execute('SELECT data,result FROM workspace WHERE id=1').fetchone()
    if not row or not row['result']:
        return []
    data, result = json.loads(row['data']), json.loads(row['result'])
    if result.get('status') != 'feasible':
        return []
    clocks = {t['name']: parse_range(t['time']) for t in data['types']}
    found = {}
    for a in result.get('assignments', []):
        if a.get('date') != day.isoformat() or code not in a['worker_ids']:
            continue
        name = a['shift_id'][11:]
        clock = clocks.get(name)
        if not clock:
            continue
        start = datetime.combine(day, clock[0], TAIPEI)
        end = datetime.combine(day, clock[1], TAIPEI)
        if end <= start:
            end += timedelta(days=1)
        found[name] = {'date': day.isoformat(), 'type': name, 'start': start, 'end': end}
    return sorted(found.values(), key=lambda s: s['start'])


def match_shift(db, code, instant):
    """上班打卡時對應班別：開始前 EARLY_WINDOW 到結束之間；多筆取開始時間最近者。"""
    local = instant.astimezone(TAIPEI).date()
    options = [s for d in (-1, 0, 1) for s in shifts_for(db, code, local + timedelta(days=d))
               if s['start'] - timedelta(minutes=EARLY_WINDOW_MINUTES) <= instant < s['end']]
    return min(options, key=lambda s: abs(s['start'] - instant), default=None)


def effective_time(value, received):
    if not value or value.client_time is None:
        return received
    client = value.client_time.astimezone(timezone.utc)
    if client > received + timedelta(minutes=FUTURE_SKEW_MINUTES):
        raise ValueError('打卡時間不可晚於目前時間。')
    if client < received - timedelta(hours=MAX_OFFLINE_HOURS):
        raise ValueError('離線打卡超過可補傳的時間。')
    return client


def punch(db, code, value, request_key=None):
    """在呼叫者 BEGIN IMMEDIATE 交易內寫入一筆打卡，回傳該筆編號。

    帶 request_key 時，同一員工重送相同內容會回傳第一次寫入的編號，不再新增。
    先查識別碼再驗證時間與順序，回應遺失後即使狀態已改變或超過補傳時間，仍找得到原紀錄。
    """
    if request_key is None:
        return _write(db, code, value)
    client_time = value.client_time and value.client_time.astimezone(timezone.utc).isoformat()
    sent = db.execute('SELECT * FROM punch_requests WHERE code=? AND request_key=?', (code, request_key)).fetchone()
    if sent:
        if (sent['kind'], sent['client_time']) != (value.kind, client_time):
            raise Conflict('同一打卡識別碼已用於不同內容，請改用新的識別碼。')
        return sent['punch_id']
    punch_id = _write(db, code, value)
    db.execute('INSERT INTO punch_requests(code,request_key,kind,client_time,punch_id) VALUES (?,?,?,?,?)',
               (code, request_key, value.kind, client_time, punch_id))
    return punch_id


def _write(db, code, value):
    received = now()
    at = effective_time(value, received)
    last = db.execute('SELECT * FROM punches WHERE code=? ORDER BY punched_at DESC, id DESC LIMIT 1', (code,)).fetchone()
    opened = last if last and last['kind'] == 'in' else None
    if value.kind == 'in':
        if opened:
            raise Conflict('已經上班打卡，請先下班打卡。')
        if last and datetime.fromisoformat(last['punched_at']) >= at:
            raise ValueError('打卡時間不可早於上一筆紀錄。')
        shift = match_shift(db, code, at)
        cursor = db.execute('INSERT INTO punches(code,kind,punched_at,received_at,shift_date,shift_type,shift_start,shift_end) VALUES (?,?,?,?,?,?,?,?)',
                            (code, 'in', at.isoformat(), received.isoformat(), shift and shift['date'], shift and shift['type'],
                             shift and shift['start'].isoformat(), shift and shift['end'].isoformat()))
    else:
        if not opened:
            raise Conflict('尚未上班打卡，無法下班打卡。')
        if at <= datetime.fromisoformat(opened['punched_at']):
            raise ValueError('下班時間必須晚於上班時間。')
        cursor = db.execute('INSERT INTO punches(code,kind,punched_at,received_at,pair_id) VALUES (?,?,?,?,?)',
                            (code, 'out', at.isoformat(), received.isoformat(), opened['id']))
    return cursor.lastrowid


def evaluate(row_in, row_out, current):
    """把一組上下班紀錄與班別比對。row_in 必有；row_out 可為 None。"""
    start = datetime.fromisoformat(row_in['shift_start']) if row_in['shift_start'] else None
    end = datetime.fromisoformat(row_in['shift_end']) if row_in['shift_end'] else None
    in_at = datetime.fromisoformat(row_in['punched_at'])
    out_at = datetime.fromisoformat(row_out['punched_at']) if row_out else None
    late = early = 0
    arrived_early = 0
    if start:
        diff = int((_minute(in_at) - start).total_seconds() // 60)
        late = diff if diff > GRACE_MINUTES else 0
        arrived_early = -diff if diff < 0 else 0
    if end and out_at:
        early = max(0, int((end - _minute(out_at)).total_seconds() // 60))
    if not start:
        status = 'unscheduled'
    elif not out_at:
        status = 'in_progress' if current <= end else 'missing_out'
    else:
        status = {(False, False): 'normal', (True, False): 'late', (False, True): 'early_leave', (True, True): 'late_and_early_leave'}[(late > 0, early > 0)]
    return {'id': row_in['id'], 'code': row_in['code'], 'status': status,
            'shift': {'date': row_in['shift_date'], 'type': row_in['shift_type'], 'start': _iso(start), 'end': _iso(end)} if start else None,
            'in_at': _iso(in_at), 'out_at': _iso(out_at),
            'late_minutes': late, 'early_leave_minutes': early, 'arrived_early_minutes': arrived_early,
            'worked_minutes': int((out_at - in_at).total_seconds() // 60) if out_at else None,
            'offline': _late_upload(row_in) or bool(row_out and _late_upload(row_out))}


def _late_upload(row):
    return abs(datetime.fromisoformat(row['received_at']) - datetime.fromisoformat(row['punched_at'])) > timedelta(minutes=FUTURE_SKEW_MINUTES)


def records(db, code, first, last):
    """臺灣日期 first～last（含）內上班的打卡組，新到舊。"""
    lo = datetime.combine(first, time.min, TAIPEI).astimezone(timezone.utc).isoformat()
    hi = datetime.combine(last + timedelta(days=1), time.min, TAIPEI).astimezone(timezone.utc).isoformat()
    ins = db.execute("SELECT * FROM punches WHERE code=? AND kind='in' AND punched_at>=? AND punched_at<? ORDER BY punched_at DESC", (code, lo, hi)).fetchall()
    outs = {r['pair_id']: r for r in db.execute("SELECT * FROM punches WHERE code=? AND kind='out'", (code,))}
    current = now()
    return [evaluate(r, outs.get(r['id']), current) for r in ins]


def me(db, code, first, last):
    last_punch = db.execute('SELECT kind FROM punches WHERE code=? ORDER BY punched_at DESC, id DESC LIMIT 1', (code,)).fetchone()
    current = now()
    today = current.astimezone(TAIPEI).date()
    upcoming = [s for d in (-1, 0, 1) for s in shifts_for(db, code, today + timedelta(days=d)) if s['end'] > current][:1]
    shift = upcoming[0] if upcoming else None
    return {'code': code, 'state': 'working' if last_punch and last_punch['kind'] == 'in' else 'idle',
            'next_shift': {'date': shift['date'], 'type': shift['type'], 'start': _iso(shift['start']), 'end': _iso(shift['end'])} if shift else None,
            'items': records(db, code, first, last)}


def daily(db, day):
    """管理者單日比對：每位在班表上的員工一列，加上當日未排班卻打卡者。"""
    staff.migrate(db)
    current = now()
    rows = []
    paired = set()
    day_records = {}
    for w in staff.records(db):
        for rec in records(db, w['code'], day - timedelta(days=1), day + timedelta(days=1)):
            if rec['shift'] and rec['shift']['date'] == day.isoformat() or not rec['shift'] and rec['in_at'][:10] == day.isoformat():
                day_records.setdefault(w['code'], []).append(rec)
    for w in staff.records(db):
        code = w['code']
        for shift in shifts_for(db, code, day):
            hit = next((r for r in day_records.get(code, []) if r['shift'] and r['shift']['type'] == shift['type']), None)
            if hit:
                paired.add(hit['id'])
                rows.append({**hit, 'name': w['name']})
            else:
                rows.append({'id': None, 'code': code, 'name': w['name'], 'status': 'no_punch' if current >= shift['start'] else 'upcoming',
                             'shift': {'date': shift['date'], 'type': shift['type'], 'start': _iso(shift['start']), 'end': _iso(shift['end'])},
                             'in_at': None, 'out_at': None, 'late_minutes': 0, 'early_leave_minutes': 0, 'arrived_early_minutes': 0,
                             'worked_minutes': None, 'offline': False})
        rows += [{**r, 'name': w['name']} for r in day_records.get(code, []) if r['id'] not in paired]
    rows.sort(key=lambda r: (r['shift']['start'] if r['shift'] else r['in_at'], r['code']))
    return {'date': day.isoformat(), 'items': rows}
