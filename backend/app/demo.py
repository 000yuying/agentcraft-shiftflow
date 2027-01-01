"""公開示範模式：設定、示範帳號、示範工作資料與重置。"""
import json
import os
import secrets
import sqlite3
from . import auth

ACCOUNTS = (
    {'email': 'manager@test.com', 'role': 'manager', 'label': '排班管理者'},
    {'email': 'viewer@test.com', 'role': 'viewer', 'label': '檢視者'},
)
PASSWORD_ENV = 'SHIFTFLOW_DEMO_PASSWORD'
# 與 frontend/schedule-model.js 的 demoWorkspace() 相同；tests/test_demo.py 以 Node 實際比對兩邊一致。
WORKERS = ('林沐晴', '陳星禾', '黃以安', '張予晨', '李書澄', '王若竹', '吳映彤', '劉景川', '蔡知夏', '楊沛然', '許念秋', '鄭宇森')
TYPES = ({'name': '早班', 'time': '07:00–15:00', 'color': 'amber'},
         {'name': '中班', 'time': '15:00–23:00', 'color': 'mid'},
         {'name': '晚班', 'time': '23:00–07:00', 'color': 'late'})
START = '2026-12-07'
DEMO_EMPLOYEE = '陳星禾'


def _env(name):
    value = os.environ.get(name, '').strip()
    return value or None


def enabled():
    return (_env('SHIFTFLOW_DEMO_MODE') or 'false').lower() == 'true'


def password():
    """合格（12～1024 字元）才回傳，否則為 None。"""
    value = os.environ.get(PASSWORD_ENV) or None
    return value if value and 12 <= len(value) <= 1024 else None


def reset_minutes():
    value = _env('SHIFTFLOW_DEMO_RESET_MINUTES')
    if value is None:
        return 60
    if not value.isascii() or not value.isdecimal() or not 1 <= int(value) <= 1440:
        raise ValueError('SHIFTFLOW_DEMO_RESET_MINUTES 必須是 1 至 1440 的整數。')
    return int(value)


def info():
    """GET /api/demo 的內容；示範模式關閉時為 None。"""
    if not enabled():
        return None
    return {'demo': True, 'reset_minutes': reset_minutes(),
            'accounts': [dict(account) for account in ACCOUNTS], 'password': password()}


def workspace():
    from datetime import date, timedelta
    start = date.fromisoformat(START)
    days = [(start + timedelta(days=i)).isoformat() for i in range(7)]
    names = [t['name'] for t in TYPES]
    return {'start': START,
            'workers': [{'name': n, 'max': 5, 'types': list(names), 'days': list(range(7))} for n in WORKERS],
            'types': [dict(t) for t in TYPES],
            'demand': {f'{day}_{name}': 2 for day in days for name in names}}


def reset():
    """清除帳號、工作階段、登入紀錄、工作區與已保存班表，重建示範帳號與示範工作資料；單一交易，失敗整筆回滾。"""
    if not enabled():
        raise ValueError('示範模式未開啟（SHIFTFLOW_DEMO_MODE=true），拒絕重置。')
    secret = password()
    if not secret:
        raise ValueError(f'{PASSWORD_ENV} 未設定或不足 12 字元，拒絕重置。')
    from . import staff, stores
    from .scheduling import solve_schedule
    from .workspace import Workspace
    data = workspace()
    # 先在交易外求解，讓訪客第一次登入就看到排好的週班表。
    result = solve_schedule(Workspace.model_validate(data).payload(), data['types'])
    users = []
    for account in ACCOUNTS:
        salt = secrets.token_hex(16)
        users.append((account['email'], account['role'], salt, auth.password_hash(secret, salt)))
    with auth.database() as db:
        db.execute('BEGIN IMMEDIATE')
        try:
            for table in ('publication_recipients', 'publications', 'sessions', 'attempts', 'users', 'workspace', 'schedules', 'staff', 'staff_history', 'availability_windows', 'availabilities', 'leave_attachments', 'leave_requests', 'punches', 'punch_requests'):
                db.execute(f'DELETE FROM {table}')
            db.executemany('INSERT INTO users VALUES (?, ?, ?, ?)', users)
            db.execute('INSERT INTO workspace VALUES (1, ?, ?)', (json.dumps(data, ensure_ascii=False), json.dumps(result, ensure_ascii=False)))
            # 帳號重建後不得沿用舊的總部授權或班表所屬門市。
            stores.schema(db)
            db.execute('DELETE FROM hq_access')
            db.execute('DELETE FROM stores')
            # 檢視者帳號連到一位示範員工，才能試用「我的班表」與發布通知。
            staff.migrate(db)
            person = next(w for w in staff.records(db) if w['name'] == DEMO_EMPLOYEE)
            staff.record_change(db, person, {**person, 'account_username': ACCOUNTS[1]['email'], 'account_status': 'active'}, '示範資料')
        except sqlite3.Error:
            db.rollback()
            raise
    return f'示範資料已重置：{len(users)} 個帳號、{len(WORKERS)} 位員工、{len(TYPES)} 種班別。'
