"""班表發布快照與系統內收件紀錄；提供本人最新發布版，不提供外部傳送。"""
import hashlib
import json
from datetime import date, datetime, timedelta, timezone
from typing import Annotated, Literal
from pydantic import Field, StrictInt, StringConstraints
from . import staff
from .workspace import Record

LIMITATIONS = ['已檢查連續上班天數、兩班間隔與請假衝突；加班時數、例假、休息日與國定假日未檢查，不代表班表已符合勞動法規。',
                '僅建立系統內通知；不傳送簡訊、Email 或推播。']

Source = Literal['workspace', 'saved']


class PublishWrite(Record):
    source: Source
    revision: Annotated[str, StringConstraints(pattern=r'^[a-f0-9]{64}$')]
    expected_version: Annotated[StrictInt, Field(ge=0)]
    # 有「建議確認」項目時，帶回草稿 check.confirm_token 表示店長已確認這些內容。
    confirm_token: Annotated[str, StringConstraints(pattern=r'^[a-f0-9]{64}$')] | None = None


class Conflict(ValueError):
    pass


def encoded(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'))


def week_key(value):
    week = date.fromisoformat(value)
    if week.isoformat() != value:
        raise ValueError()
    week + timedelta(days=6)
    return week


def validate_result(payload, result, week, people):
    """驗證已保存的指派，不重新求解改變管理者已檢視的班表。"""
    if not result or result.get('status') != 'feasible':
        raise Conflict('班表尚未產生可行結果，請重新產生並保存。')
    workers = {w['id']: w for w in payload['workers']}
    shifts = {s['id']: s for s in payload['shifts']}
    if not workers or not shifts or not workers.keys() <= people.keys():
        raise Conflict('班表員工須明確對應現有員工編號。')
    if any(not week <= date.fromisoformat(s['date']) <= week + timedelta(days=6) for s in shifts.values()):
        raise Conflict('班表日期不在指定的七日區間。')
    assignments = result['assignments']
    if len(assignments) != len(shifts) or {a['shift_id'] for a in assignments} != shifts.keys():
        raise Conflict('保存的班表指派不完整，請重新產生。')
    counts, days = {}, set()
    for a in assignments:
        shift = shifts[a['shift_id']]
        ids = a['worker_ids']
        if a['date'] != shift['date'] or len(ids) != shift['demand'] or len(set(ids)) != len(ids):
            raise Conflict('保存的班表需求與指派不一致。')
        for code in ids:
            if code not in workers or not people[code]['active'] or a['shift_id'] not in workers[code]['available']:
                raise Conflict('班表包含無效員工或不可上班時段。')
            if (code, a['date']) in days:
                raise Conflict('同一員工同日不可重複排班。')
            days.add((code, a['date']))
            counts[code] = counts.get(code, 0) + 1
            if counts[code] > workers[code]['max_shifts']:
                raise Conflict('班表超過員工班數上限。')


def candidate(db, week, source):
    data, result = staff.migrate(db)
    people = {w['code']: w for w in staff.records(db)}
    if source == 'workspace':
        if not data or data['start'] != week.isoformat():
            raise Conflict('工作區沒有指定週的班表。')
        payload = staff.scheduling_payload(db, data)
        types = data['types']
    else:
        row = db.execute('SELECT payload,result FROM schedules WHERE id=1').fetchone()
        if not row:
            raise Conflict('尚未保存班表。')
        payload, result = json.loads(row['payload']), json.loads(row['result'])
        types = []  # 舊 schedules 沒有班別時段／色彩，不從其他草稿猜測。
    validate_result(payload, result, week, people)
    snapshot = {'source': source, 'payload': payload, 'result': result, 'types': types,
                'workers': [{'code': code, 'name': people[code]['name']} for code in sorted(w['id'] for w in payload['workers'])]}
    revision = hashlib.sha256(encoded(snapshot).encode()).hexdigest()
    return revision, snapshot, people


def latest_version(db, week):
    return db.execute('SELECT coalesce(max(version),0) FROM publications WHERE week_start=?', (week.isoformat(),)).fetchone()[0]


def draft(db, week, source):
    from . import publish_check  # rest_interval 會讀發布版，延後匯入避免循環
    revision, snapshot, _ = candidate(db, week, source)
    return {'week_start': week.isoformat(), 'latest_version': latest_version(db, week),
            'revision': revision, 'snapshot': snapshot, 'check': publish_check.build(db, week, snapshot),
            'limitations': LIMITATIONS}


def publication(db, week, version):
    row = db.execute('SELECT * FROM publications WHERE week_start=? AND version=?', (week.isoformat(), version)).fetchone()
    if not row:
        raise LookupError()
    snapshot = json.loads(row['snapshot'])
    confirmed = snapshot.pop('confirmed_items', [])
    recipients = [dict(r) for r in db.execute('SELECT code,status,read_at FROM publication_recipients WHERE publication_id=? ORDER BY code', (row['id'],))]
    return {'week_start': row['week_start'], 'version': row['version'], 'revision': row['revision'],
            'published_at': row['published_at'], 'published_by': row['actor'],
            'latest_version': latest_version(db, week), 'confirmed_items': confirmed,
            'snapshot': snapshot, 'recipients': recipients, 'limitations': LIMITATIONS}


def publish(db, week, value, actor):
    from . import publish_check
    # expected_version + revision 是重送識別；先查既有結果，草稿改動後重試亦不再通知。
    row = db.execute('SELECT revision,snapshot FROM publications WHERE week_start=? AND version=?',
                     (week.isoformat(), value.expected_version + 1)).fetchone()
    if row and row['revision'] == value.revision and json.loads(row['snapshot'])['source'] == value.source:
        return publication(db, week, value.expected_version + 1)
    if latest_version(db, week) != value.expected_version:
        raise Conflict('發布版本已變更，請重新取得草稿。')
    revision, snapshot, people = candidate(db, week, value.source)
    if revision != value.revision:
        raise Conflict('草稿已變更，請重新取得並確認班表。')
    if value.expected_version:
        previous = publication(db, week, value.expected_version)
        if previous['revision'] == revision:
            return previous
    # 檢查一律由伺服器重算；請假等資料可能在店長看完清單後才變動。
    check = publish_check.build(db, week, snapshot)
    if not check['can_publish']:
        raise Conflict(f"還有 {check['counts']['block']} 項必須修正，無法發布。")
    if check['confirm_token'] != value.confirm_token:
        raise Conflict('有需要確認的項目，請重新檢查並逐項確認後再發布。')
    at = datetime.now(timezone.utc).isoformat()
    # 一併留下店長確認過的內容，發布後才分得出哪些是新狀況；不計入 revision。
    stored = {**snapshot, 'confirmed_items': [{k: i[k] for k in ('id', 'title', 'detail')} for i in check['items'] if i['level'] == 'warn']}
    cursor = db.execute('INSERT INTO publications(week_start,version,revision,snapshot,published_at,actor) VALUES (?,?,?,?,?,?)',
                        (week.isoformat(), value.expected_version + 1, revision, encoded(stored), at, actor))
    for w in snapshot['workers']:
        person = people[w['code']]
        username = person['account_username']
        exists = username and db.execute('SELECT 1 FROM users WHERE username=?', (username,)).fetchone()
        status = 'recorded' if exists and person['active'] and person['account_status'] == 'active' else 'unavailable'
        db.execute('INSERT INTO publication_recipients(publication_id,code,username,status) VALUES (?,?,?,?)',
                   (cursor.lastrowid, w['code'], username if status == 'recorded' else None, status))
    return publication(db, week, value.expected_version + 1)


def notifications(db, username, code, notification_id=None):
    rows = db.execute('''SELECT r.id,p.week_start,p.version,p.published_at,r.read_at
        FROM publication_recipients r JOIN publications p ON p.id=r.publication_id
        WHERE r.username=? AND r.code=? AND r.status='recorded' ORDER BY r.id DESC''', (username, code)).fetchall()
    if notification_id is not None:
        row = next((r for r in rows if r['id'] == notification_id), None)
        if not row:
            raise LookupError()
        if not row['read_at'] and row['version'] != latest_version(db, date.fromisoformat(row['week_start'])):
            raise Conflict('班表已更新，請重新確認。')
        db.execute('UPDATE publication_recipients SET read_at=coalesce(read_at,?) WHERE id=?',
                   (datetime.now(timezone.utc).isoformat(), notification_id))
        return next(i for i in notifications(db, username, code)['items'] if i['id'] == notification_id)
    # 通知不補發，但發布後才連結帳號的員工仍要看得到自己的班表，所以另列最新版有本人的週次。
    weeks = db.execute('''SELECT p.week_start FROM publications p JOIN publication_recipients r ON r.publication_id=p.id
        WHERE r.code=? AND p.version=(SELECT max(version) FROM publications WHERE week_start=p.week_start)
        ORDER BY p.week_start DESC''', (code,)).fetchall()
    return {'items': [{**dict(r), 'title': '班表已發布', 'channel': 'in_app'} for r in rows], 'weeks': [w['week_start'] for w in weeks]}


def own_publication(db, week, code):
    """只投影指定週最新版本的本人班次，絕不退回較舊版本。"""
    version = latest_version(db, week)
    if not version:
        raise LookupError()
    value = publication(db, week, version)
    snapshot = value['snapshot']
    if not any(w['code'] == code for w in snapshot['workers']):
        raise LookupError()
    assigned = {a['shift_id'] for a in snapshot['result']['assignments'] if code in a['worker_ids']}
    return {'week_start': value['week_start'], 'version': version,
            'published_at': value['published_at'], 'code': code,
            'shifts': [{'id': s['id'], 'date': s['date']} for s in snapshot['payload']['shifts'] if s['id'] in assigned],
            'types': snapshot['types'], 'limitations': LIMITATIONS}
