"""SHIFT-S034：門市資料模型、總部授權與多店總覽查詢。

門市名稱沿用員工資料的主店／可上班門市；現行工作區與發布班表只有一份，
須由維運者指定所屬門市後，該店才有班表指標。
"""
from datetime import datetime, timedelta
import json
from zoneinfo import ZoneInfo
from . import staff

TAIPEI = ZoneInfo('Asia/Taipei')
LIMITATIONS = ['目前系統只有一份班表，只有指定的班表所屬門市提供發布與人力指標；其他門市顯示尚無資料。',
               '人事成本、營收、規則警示、加班、跨店支援班次與發布截止日尚無資料來源，未提供。']


class Forbidden(PermissionError):
    pass


def schema(db):
    """只新增資料表，不改寫既有資料；可重複執行。"""
    db.execute('CREATE TABLE IF NOT EXISTS stores (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL UNIQUE, holds_schedule INTEGER NOT NULL DEFAULT 0 CHECK(holds_schedule IN (0,1)))')
    db.execute('CREATE UNIQUE INDEX IF NOT EXISTS one_schedule_store ON stores(holds_schedule) WHERE holds_schedule=1')
    db.execute('CREATE TABLE IF NOT EXISTS hq_access (username TEXT PRIMARY KEY)')


def store_code(number):
    return f'ST-{number:03d}'


def store_names(person):
    return {name for name in [person.get('home_store'), *person.get('available_stores', [])] if name}


def sync(db):
    """為員工資料中出現的門市名稱配發固定編號，回傳員工清單。"""
    schema(db)
    staff.migrate(db)
    people = staff.records(db)
    known = {r['name'] for r in db.execute('SELECT name FROM stores')}
    names = set().union(*(store_names(p) for p in people)) - known
    db.executemany('INSERT INTO stores(name) VALUES (?)', [(name,) for name in sorted(names)])
    return people


def grant_hq(db, username):
    schema(db)
    username = username.strip().casefold()
    if not db.execute('SELECT 1 FROM users WHERE username=?', (username,)).fetchone():
        raise ValueError('帳號不存在。')
    db.execute('INSERT OR IGNORE INTO hq_access VALUES (?)', (username,))


def revoke_hq(db, username):
    schema(db)
    if not db.execute('DELETE FROM hq_access WHERE username=?', (username.strip().casefold(),)).rowcount:
        raise ValueError('這個帳號沒有總部權限。')


def set_schedule_store(db, name):
    """指定現行班表所屬門市；name 為 None 時取消指定。"""
    sync(db)
    if name is not None:
        name = name.strip()
        if not db.execute('SELECT 1 FROM stores WHERE name=?', (name,)).fetchone():
            raise ValueError('找不到門市；請先在員工資料設定主店或可上班門市。')
    db.execute('UPDATE stores SET holds_schedule=0 WHERE holds_schedule=1')
    if name is not None:
        db.execute('UPDATE stores SET holds_schedule=1 WHERE name=?', (name,))


def access(db, user, people):
    """回傳可查看的門市名稱；None 代表全部門市（總部）。"""
    linked = [p for p in people if p['account_username'] == user['username']]
    if db.execute('SELECT 1 FROM hq_access WHERE username=?', (user['username'],)).fetchone():
        if any(not p['active'] for p in linked):
            raise Forbidden('員工資料已停用。')
        return None
    if user['role'] != 'manager':
        raise Forbidden('沒有查看門市總覽的權限。')
    if len(linked) != 1 or not linked[0]['active'] or linked[0]['account_status'] != 'active' or not linked[0]['home_store']:
        raise Forbidden('帳號尚未連結啟用中的員工與主店。')
    return linked[0]['home_store']


def coverage(assigned, required):
    return None if assigned is None or not required else round(assigned * 100 / required, 1)


def schedule_overview(db, week):
    """指定週的班表指標；有發布版時以最新發布快照為準，否則看工作區草稿。"""
    days = [(week + timedelta(days=i)).isoformat() for i in range(7)]
    value = {'status': 'not_created', 'version': None, 'published_at': None, 'recipient_count': None,
             'read_count': None, 'unavailable_count': None, 'generated': False,
             'required': None, 'assigned': None, 'shortage': None, 'coverage_percent': None, 'days': []}
    row = db.execute('SELECT id,version,snapshot,published_at FROM publications WHERE week_start=? ORDER BY version DESC LIMIT 1',
                     (week.isoformat(),)).fetchone()
    if row:
        snapshot = json.loads(row['snapshot'])
        payload, result = snapshot['payload'], snapshot['result']
        counts = db.execute('''SELECT count(*) AS total, count(read_at) AS read,
            coalesce(sum(status='unavailable'),0) AS unavailable
            FROM publication_recipients WHERE publication_id=?''', (row['id'],)).fetchone()
        value.update(status='published', version=row['version'],
                     published_at=datetime.fromisoformat(row['published_at']).astimezone(TAIPEI).isoformat(),
                     recipient_count=counts['total'], read_count=counts['read'], unavailable_count=counts['unavailable'])
    else:
        # sync() 已在同一交易完成舊資料轉換，此處直接讀取。
        current = db.execute('SELECT data,result FROM workspace WHERE id=1').fetchone()
        data = json.loads(current['data']) if current else None
        if not data or data['start'] != week.isoformat():
            return value
        result = json.loads(current['result']) if current['result'] else None
        payload = staff.scheduling_payload(db, data)
        value['status'] = 'draft'
    generated = bool(result) and result.get('status') == 'feasible'
    assigned = {a['shift_id']: len(a['worker_ids']) for a in result['assignments']} if generated else {}
    for day in days:
        shifts = [s for s in payload['shifts'] if s['date'] == day]
        ids = {s['id'] for s in shifts}
        required = sum(s['demand'] for s in shifts)
        done = sum(assigned.get(i, 0) for i in ids) if generated else None
        value['days'].append({
            'date': day, 'required': required, 'assigned': done,
            # 每週最多班數為 0 者求解器不會排入，不算可排人力。
            'available': sum(1 for w in payload['workers'] if w['max_shifts'] > 0 and ids.intersection(w['available'])),
            'shortage': None if done is None else max(0, required - done)})
    required = sum(d['required'] for d in value['days'])
    done = sum(d['assigned'] for d in value['days']) if generated else None
    value.update(generated=generated, required=required, assigned=done,
                 shortage=sum(d['shortage'] for d in value['days']) if generated else None,
                 coverage_percent=coverage(done, required))
    return value


def overview(db, user, week, store_id=None):
    """一次讀取後在記憶體分組，查詢次數不隨門市數增加。"""
    people = sync(db)
    own = access(db, user, people)
    active = [p for p in people if p['active']]
    referenced = set().union(*(store_names(p) for p in active))
    rows = [r for r in db.execute('SELECT * FROM stores ORDER BY id')
            if (own is None or r['name'] == own) and (r['name'] in referenced or r['holds_schedule'])]
    if store_id is not None:
        # 不存在與無權查看回覆相同，避免以編號探知其他門市。
        rows = [r for r in rows if store_code(r['id']) == store_id]
        if not rows:
            raise LookupError()

    window_open = db.execute('SELECT 1 FROM availability_windows WHERE week_start=?', (week.isoformat(),)).fetchone()
    submitted = {r['code'] for r in db.execute('SELECT code FROM availabilities WHERE week_start=?', (week.isoformat(),))}
    stores, visible = [], {}
    for row in rows:
        name = row['name']
        home = [p for p in active if p['home_store'] == name]
        support = [p for p in active if p['home_store'] != name and name in p['available_stores']]
        visible.update((p['code'], p) for p in home)
        part_time = [p for p in home if (p['employment_type'] or p['role']) in ('兼職', '工讀')]
        stores.append({
            'id': store_code(row['id']), 'name': name,
            'managers': [{'code': p['code'], 'name': p['name']} for p in home if p['role'] == '店長'],
            'staff_count': len(home),
            'cross_store_staff_count': sum(1 for p in home if store_names(p) - {name}),
            'support_available_count': len(support),
            'availability_missing_count': sum(1 for p in part_time if p['code'] not in submitted) if window_open else None,
            'schedule': schedule_overview(db, week) if row['holds_schedule'] else None})

    value = {'week_start': week.isoformat(), 'week_end': (week + timedelta(days=6)).isoformat(),
             'generated_at': datetime.now(TAIPEI).isoformat(), 'scope': 'all' if own is None else 'own',
             'limitations': LIMITATIONS}
    if store_id is not None:
        return {**value, 'store': stores[0]}
    schedules = [s['schedule'] for s in stores if s['schedule']]
    percents = [s['coverage_percent'] for s in schedules if s['coverage_percent'] is not None]
    value['summary'] = {
        'store_count': len(stores), 'staff_count': len(visible),
        'cross_store_staff_count': sum(1 for p in visible.values() if len(store_names(p)) > 1),
        'stores_with_schedule_data': len(schedules),
        'unpublished_count': sum(1 for s in schedules if s['status'] != 'published') if schedules else None,
        'average_coverage_percent': round(sum(percents) / len(percents), 1) if percents else None}
    value['stores'] = stores
    return value


def next_week(today=None):
    """臺灣時間的下週一。"""
    today = today or datetime.now(TAIPEI).date()
    return today + timedelta(days=7 - today.weekday())
