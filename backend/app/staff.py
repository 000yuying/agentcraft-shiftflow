"""員工資料、編號轉換與 SQLite 交易；保留既有帳號角色，支援明確連結帳號的停用。"""
import copy
import json
from datetime import date, datetime, timezone
from typing import Annotated, Literal
from pydantic import Field, StrictBool, StrictInt, StringConstraints, model_validator
from .workspace import Record, Worker, Name, Workspace

Text = Annotated[str, StringConstraints(strip_whitespace=True, max_length=120)]
ROLES = ['店長', '副店長', '正職', '兼職', '工讀']
SKILLS = ['收銀', '咖啡', '外場', '開店', '關店', '夜班', '廚房', '教育訓練']
LEVELS = ['未具備', '學習中', '可獨立', '可帶人']


class AccountDisableError(ValueError):
    """帳號停用防護，可直接提供給使用者的固定訊息。"""


class Document(Record):
    name: Name
    kind: Literal['certificate', 'consent', 'document'] = 'document'
    status: Literal['missing', 'pending', 'valid', 'expired', 'signed', 'unsigned'] = 'missing'
    valid_until: date | None = None
    signed_on: date | None = None


class StaffInput(Worker):
    role: Literal['店長', '副店長', '正職', '兼職', '工讀'] | None = None
    employment_type: Literal['正職', '兼職', '工讀'] | None = None
    skills: Annotated[dict[Name, Literal['未具備', '學習中', '可獨立', '可帶人']], Field(max_length=30)] = Field(default_factory=dict)
    home_store: Name | None = None
    available_stores: Annotated[list[Name], Field(max_length=30)] = Field(default_factory=list)
    hired_on: date | None = None
    phone: Text | None = None
    email: Text | None = None
    emergency_contact: Text | None = None
    emergency_phone: Text | None = None
    documents: Annotated[list[Document], Field(max_length=30)] = Field(default_factory=list)
    last_login_at: datetime | None = None
    account_username: Text | None = None
    account_status: Literal['unlinked', 'invited', 'active', 'disabled'] = 'unlinked'
    notification_channels: Annotated[list[Literal['app', 'sms', 'email']], Field(max_length=3)] = Field(default_factory=list)
    weekly_hours_limit: Annotated[StrictInt, Field(ge=0, le=168)] | None = None
    monthly_overtime_limit: Annotated[StrictInt, Field(ge=0, le=744)] | None = None
    active: StrictBool = True

    @model_validator(mode='after')
    def staff_references(self):
        if len(set(self.available_stores)) != len(self.available_stores):
            raise ValueError('可上班門市不可重複')
        if self.home_store and self.home_store not in self.available_stores:
            raise ValueError('主店須列入可上班門市')
        if len(set(self.notification_channels)) != len(self.notification_channels):
            raise ValueError('通知方式不可重複')
        if len({d.name for d in self.documents}) != len(self.documents):
            raise ValueError('文件名稱不可重複')
        return self


class StaffRecord(StaffInput):
    code: Annotated[str, StringConstraints(pattern=r'^E-[0-9]{3,6}$')]


def records(db):
    return [json.loads(r['data']) for r in db.execute('SELECT data FROM staff ORDER BY code')]


def next_code(db):
    number = max((int(r['code'][2:]) for r in db.execute('SELECT code FROM staff')), default=0) + 1
    if number > 999999:
        raise ValueError('員工編號已用盡')
    return f'E-{number:03d}'


def record_change(db, before, after, actor):
    fields = [k for k in after if before is None or before.get(k) != after[k]]
    if not fields:
        return
    db.execute('INSERT OR REPLACE INTO staff VALUES (?,?)', (after['code'], json.dumps(after, ensure_ascii=False)))
    # 聯絡資料只記欄位名稱；設定欄位保留修改前後值供畫面呈現。
    visible = {'role', 'employment_type', 'skills', 'home_store', 'available_stores', 'documents',
               'account_status', 'notification_channels', 'weekly_hours_limit', 'monthly_overtime_limit', 'active', 'max', 'types', 'days'}
    changes = {k: {'before': before.get(k) if before else None, 'after': after[k]} for k in fields if k in visible}
    db.execute('INSERT INTO staff_history(code,at,actor,fields,changes) VALUES (?,?,?,?,?)',
               (after['code'], datetime.now(timezone.utc).isoformat(), actor, json.dumps(fields), json.dumps(changes, ensure_ascii=False)))


def aliases(workers):
    """舊介面仍以唯一顯示姓名比對；同名與極長姓名使用編號避免碰撞。"""
    names = [w['name'] for w in workers]
    result = {w['code']: (w['name'] if names.count(w['name']) == 1 else f"{w['name'][:65]}（{w['code']}）") for w in workers}
    if len(set(result.values())) != len(result):
        return {w['code']: w['code'] for w in workers}
    return result


def current_aliases(db):
    """呼叫前須先 migrate。目前工作區員工沿用畫面上的相容姓名；已移出者撞名時讓位，全體保持唯一。"""
    row = db.execute('SELECT data FROM workspace WHERE id=1').fetchone()
    mapping = aliases(json.loads(row['data'])['workers']) if row else {}
    everyone = aliases(records(db))
    used = set(mapping.values())
    for code, label in everyone.items():
        if code in mapping:
            continue
        # 與已用姓名或他人編號相同時退回自己的編號；連編號都被當成本名時再加註。
        if label in used or (label != code and label in everyone):
            label = code
        while label in used:
            label += '（已移出）'
        mapping[code] = label
        used.add(label)
    return mapping


def remap_result(result, mapping):
    value = copy.deepcopy(result)
    if value:
        for a in value.get('assignments', []):
            a['worker_ids'] = [mapping.get(i, i) for i in a['worker_ids']]
    return value


def migrate(db):
    """在呼叫者 BEGIN IMMEDIATE 交易內，為舊工作區補固定編號並轉換保存結果。"""
    row = db.execute('SELECT data,result FROM workspace WHERE id=1').fetchone()
    if not row:
        return None, None
    data = json.loads(row['data'])
    result = json.loads(row['result']) if row['result'] else None
    changed = False
    mapping = {}
    for worker in data['workers']:
        if not worker.get('code'):
            code = next_code(db)
            mapping[worker['name']] = code
            worker['code'] = code
            changed = True
        old = db.execute('SELECT data FROM staff WHERE code=?', (worker['code'],)).fetchone()
        if not old:
            value = StaffRecord.model_validate(worker).model_dump(mode='json')
            record_change(db, None, value, '系統轉換')
    if changed:
        result = remap_result(result, mapping)
        save_workspace(db, data, result)
        # schedules 是獨立的舊求解契約，只有能完整對應的識別才轉換。
        row = db.execute('SELECT payload,result FROM schedules WHERE id=1').fetchone()
        if row:
            payload = json.loads(row['payload'])
            ids = [w.get('id') for w in payload.get('workers', [])]
            if ids and all(i in mapping for i in ids):
                for w in payload['workers']:
                    w['id'] = mapping[w['id']]
                latest = remap_result(json.loads(row['result']), mapping)
                db.execute('UPDATE schedules SET payload=?,result=? WHERE id=1', (json.dumps(payload), json.dumps(latest)))
    return data, result


def save_workspace(db, data, result):
    db.execute('INSERT OR REPLACE INTO workspace VALUES (1,?,?)', (json.dumps(data, ensure_ascii=False), json.dumps(result) if result is not None else None))


def present(data, result, identity):
    if data is None:
        return {'workspace': None, 'result': None}
    if identity == 'code':
        return {'workspace': data, 'result': result}
    value = copy.deepcopy(data)
    mapping = aliases(data['workers'])
    for w in value['workers']:
        w['name'] = mapping[w.pop('code')]
    return {'workspace': value, 'result': remap_result(result, mapping)}


def sync_workspace(db, incoming, actor, identity):
    old, _ = migrate(db)
    old_workers = old['workers'] if old else []
    by_code = {w['code']: w for w in records(db)}
    by_alias = {label: code for code, label in aliases(old_workers).items()}
    used = set()
    output = []
    for worker in incoming.workers:
        w = worker.model_dump(exclude={'code'})
        code = worker.code
        if identity == 'name':
            code = code or by_alias.get(w['name'])
        if not code:
            # 舊介面沒有編號；單一改名可明確保留原識別，多筆同時改名不猜測。
            incoming_aliases = {x.name for x in incoming.workers}
            unmatched_old = [x for x in old_workers if aliases(old_workers)[x['code']] not in incoming_aliases]
            unmatched_new = [x for x in incoming.workers if not x.code and x.name not in by_alias]
            if identity == 'name' and len(old_workers) == len(incoming.workers) and len(unmatched_old) == len(unmatched_new) == 1:
                code = unmatched_old[0]['code']
            elif identity == 'name' and len(old_workers) == len(incoming.workers) and len(unmatched_old) > 1 and len(unmatched_new) > 1:
                raise ValueError('多筆改名請使用員工編號')
            else:
                code = next_code(db)
        if code in used:
            raise ValueError('員工編號不可重複')
        if worker.code and code not in by_code:
            raise ValueError('請先建立員工資料')
        used.add(code)
        before = by_code.get(code)
        if before and identity == 'name' and w['name'] == aliases(old_workers).get(code):
            w['name'] = before['name']
        after = StaffRecord.model_validate({**(before or {}), **w, 'code': code}).model_dump(mode='json')
        record_change(db, before, after, actor)
        output.append({k: after[k] for k in ('code', 'name', 'max', 'types', 'days')})
    for previous in old_workers:
        if previous['code'] not in used:
            before = by_code[previous['code']]
            record_change(db, before, {**before, 'active': False}, actor)
    data = incoming.model_dump(exclude={'workers'})
    data['workers'] = output
    return data


def update_staff(db, value, code, actor):
    data, result = migrate(db)
    before_row = db.execute('SELECT data FROM staff WHERE code=?', (code,)).fetchone() if code else None
    if code and not before_row:
        raise LookupError()
    before = json.loads(before_row['data']) if before_row else None
    code = code or next_code(db)
    if value.code and value.code != code:
        raise ValueError('員工編號不可修改或指定')
    after = StaffRecord.model_validate({**value.model_dump(mode='json'), 'code': code}).model_dump(mode='json')
    if data is None:
        data = {'start': '2026-12-07', 'workers': [], 'types': [], 'demand': {}}
    worker = {k: after[k] for k in ('code', 'name', 'max', 'types', 'days')}
    existing = next((i for i, w in enumerate(data['workers']) if w['code'] == code), None)
    if existing is None:
        data['workers'].append(worker)
    else:
        data['workers'][existing] = worker
    Workspace.model_validate(data)
    after['last_login_at'] = before['last_login_at'] if before else None
    if after['account_username']:
        username = after['account_username']
        if not db.execute('SELECT 1 FROM users WHERE username=?', (username,)).fetchone():
            raise ValueError('連結帳號不存在')
        if any(w['code'] != code and w['account_username'] == username for w in records(db)):
            raise ValueError('帳號已連結其他員工')
        if after['account_status'] == 'disabled':
            if username == actor:
                raise AccountDisableError('不可停用目前登入者自己的帳號。')
            manager = db.execute("SELECT 1 FROM users WHERE username=? AND role='manager'", (username,)).fetchone()
            if manager and not db.execute('''
                SELECT 1 FROM users u WHERE u.role='manager' AND u.username<>?
                AND NOT EXISTS (SELECT 1 FROM staff s
                    WHERE json_extract(s.data, '$.account_username')=u.username
                    AND json_extract(s.data, '$.account_status')='disabled')
                ''', (username,)).fetchone():
                raise AccountDisableError('不可停用最後一個可登入的管理者帳號。')
            db.execute('DELETE FROM sessions WHERE username=?', (username,))
    record_change(db, before, after, actor)
    # 職別、技能與聯絡資料不使排班失效；姓名更新亦不改變員工編號。
    if before is None or any(before[k] != after[k] for k in ('max', 'types', 'days', 'active')):
        result = None
    save_workspace(db, data, result)
    return after


def scheduling_payload(db, data):
    payload = Workspace.model_validate(data).payload()
    disabled = {w['code'] for w in records(db) if not w['active']}
    for w in payload['workers']:
        if w['id'] in disabled:
            w['available'] = []
    return payload


def normalize_schedule(db, payload):
    """舊求解入口只轉換已知姓名；獨立求解契約的外部識別仍保留。"""
    migrate(db)
    workers = records(db)
    mapping = current_aliases(db)
    reverse = {name: code for code, name in mapping.items()}
    value = copy.deepcopy(payload)
    if isinstance(value, dict) and isinstance(value.get('workers'), list):
        inactive = {w['code'] for w in workers if not w['active']}
        for worker in value['workers']:
            if isinstance(worker, dict) and isinstance(worker.get('id'), str):
                worker['id'] = reverse.get(worker['id'], worker['id'])
                if worker['id'] in inactive:
                    worker['available'] = []
    return value, mapping


def write_workspace(value, actor, identity):
    """在工作執行緒內原子保存工作區與求解結果，避免阻塞 HTTP 事件迴圈。"""
    from .auth import database
    from .scheduling import solve_schedule
    with database() as db:
        db.execute('BEGIN IMMEDIATE')
        data = sync_workspace(db, value.workspace, actor, identity)
        result = solve_schedule(scheduling_payload(db, data), data['types']) if value.generate else None
        save_workspace(db, data, result)
        return present(data, result, identity)
