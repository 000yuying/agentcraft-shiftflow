"""SHIFT-S036 真實 SQLite：轉換、識別、資料與授權回歸。"""
import json
import pytest
from fastapi.testclient import TestClient
from app.main import app
from app import auth
from test_auth import signed, PASSWORD
from test_workspace import workspace


def seed(client):
    assert client.put('/api/workspace', json={'workspace': workspace(), 'generate': True}).status_code == 200
    return client.get('/api/staff').json()['items'][0]


def test_migration_idempotent():
    client = signed()
    data = workspace()
    result = {'status': 'feasible', 'assignments': [{'worker_ids': ['測試員工'], 'shift_id': '2026-12-07_早班', 'date': '2026-12-07'}]}
    with auth.database() as db:
        db.execute('INSERT INTO workspace VALUES (1,?,?)', (json.dumps(data), json.dumps(result)))
        db.execute('INSERT INTO schedules VALUES (1,?,?)', (json.dumps({'workers': [{'id': '測試員工'}]}), json.dumps(result)))
    first = client.get('/api/workspace?identity=code').json()
    assert first['workspace']['workers'][0]['code'] == 'E-001'
    assert first['result']['assignments'][0]['worker_ids'] == ['E-001']
    assert client.get('/api/workspace?identity=code').json() == first
    assert client.get('/api/workspace').json() == {'workspace': data, 'result': result}
    assert client.get('/api/schedules/latest').json()['result'] == result
    assert client.get('/api/schedules/latest?identity=code').json()['payload']['workers'][0]['id'] == 'E-001'
    assert len(client.get('/api/staff/E-001/history').json()['items']) == 1


def test_same_name_rename_solver_and_legacy():
    client = signed()
    first = seed(client)
    assert client.post('/api/staff', json={**first, 'code': None}).json()['code'] == 'E-002'
    data = client.get('/api/workspace?identity=code').json()['workspace']
    response = client.put('/api/workspace?identity=code', json={'workspace': data, 'generate': True})
    assert response.status_code == 200
    assert response.json()['result']['status'] == 'feasible'
    assert all(i in {'E-001', 'E-002'} for a in response.json()['result']['assignments'] for i in a['worker_ids'])
    legacy = client.get('/api/workspace').json()['workspace']
    assert len({w['name'] for w in legacy['workers']}) == 2
    assert client.put('/api/workspace', json={'workspace': legacy, 'generate': True}).status_code == 200
    first['name'] = '更名示範員工'
    assert client.put('/api/staff/E-001', json=first).status_code == 200
    assert client.get('/api/staff/E-001').json()['name'] == first['name']
    assert client.get('/api/workspace?identity=code').json()['result'] is not None


def test_fields_history_search_legacy_merge():
    client = signed()
    first = seed(client)
    first.update(role='店長', employment_type='正職', skills={'收銀': '可帶人', '咖啡': '未具備'},
                 home_store='示範甲店', available_stores=['示範甲店', '示範乙店'], hired_on='2025-09-01',
                 phone='虛構-000-123', email='fiction@example.invalid', emergency_contact='虛構聯絡人',
                 emergency_phone='虛構-000-456', documents=[{'name': '示範證照', 'status': 'valid', 'valid_until': '2027-05-31'}],
                 account_status='invited', notification_channels=['app'], weekly_hours_limit=40, monthly_overtime_limit=46)
    response = client.put('/api/staff/E-001', json=first)
    assert response.status_code == 200
    stored = response.json()
    count = len(client.get('/api/staff/E-001/history').json()['items'])
    assert client.put('/api/staff/E-001', json=stored).json() == stored
    assert len(client.get('/api/staff/E-001/history').json()['items']) == count
    assert client.get('/api/staff?q=123&employment_type=正職&account_status=invited').json()['total'] == 1
    assert client.get('/api/staff?q=999').json()['total'] == 0
    legacy = client.get('/api/workspace').json()['workspace']
    legacy['workers'][0]['name'] = '單筆更名'
    assert client.put('/api/workspace', json={'workspace': legacy}).status_code == 200
    changed = client.get('/api/staff/E-001').json()
    assert changed['name'] == '單筆更名'
    assert changed['skills'] == stored['skills']
    assert changed['phone'] == stored['phone']
    history = client.get('/api/staff/E-001/history').json()['items']
    assert history[0]['actor'] == 'manager'
    assert '虛構-000-123' not in json.dumps(history, ensure_ascii=False)


@pytest.mark.parametrize('change', [
    {'skills': {'收銀': '專家'}}, {'code': 'E-999'}, {'code': 'abc'}, {'days': [7]},
    {'hired_on': '2026-02-30'}, {'phone': 'x' * 121}, {'salary': 30000}, {'national_id': '虛構'},
    {'home_store': '示範甲店', 'available_stores': []}, {'available_stores': ['甲', '甲']},
    {'weekly_hours_limit': True}, {'documents': [{'name': '文件', 'status': '錯誤'}]},
    {'account_username': '不存在'}, {'types': ['不存在']},
])
def test_invalid_profile_atomic(change):
    client = signed()
    before = seed(client)
    history = client.get('/api/staff/E-001/history').json()
    assert client.put('/api/staff/E-001', json={**before, **change}).status_code == 422
    assert client.get('/api/staff/E-001').json() == before
    assert client.get('/api/staff/E-001/history').json() == history


def test_security_and_missing():
    client = signed()
    first = seed(client)
    assert TestClient(app).get('/api/staff').status_code == 401
    viewer = signed('viewer')
    assert viewer.get('/api/staff').status_code == 403
    assert viewer.get('/api/staff/E-001/history').status_code == 403
    assert viewer.put('/api/staff/E-001', json=first).status_code == 403
    assert client.put('/api/staff/E-001', json=first, headers={'X-CSRF-Token': ''}).status_code == 403
    assert client.post('/api/staff', json=first, headers={'Origin': 'https://outside.invalid'}).status_code == 403
    assert client.post('/api/staff', content='x' * 131073).status_code == 413
    for content in ('null', '[]', '{'):
        assert client.post('/api/staff', content=content).status_code == 422
    assert client.get('/api/staff/E-999').status_code == 404
    assert client.get('/api/staff/E-999/history').status_code == 404
    assert client.put('/api/staff/E-999', json=first).status_code == 404
    assert client.get('/api/staff').headers['cache-control'] == 'no-store'
    assert client.get('/api/staff/options').json()['skill_levels'] == ['未具備', '學習中', '可獨立', '可帶人']


def test_disable_account_without_role_change():
    client = signed()
    viewer = signed('viewer')
    first = seed(client)
    first.update(role='店長', account_username='viewer', account_status='active')
    assert client.put('/api/staff/E-001', json=first).status_code == 200
    assert viewer.get('/api/auth/me').json()['role'] == 'viewer'
    assert viewer.put('/api/workspace', json={'workspace': workspace()}).status_code == 403
    first['account_status'] = 'disabled'
    assert client.put('/api/staff/E-001', json=first).status_code == 200
    assert viewer.get('/api/auth/me').status_code == 401
    assert viewer.post('/api/auth/login', json={'username': 'viewer', 'password': PASSWORD}).status_code == 401
    first['account_status'] = 'active'
    assert client.put('/api/staff/E-001', json=first).status_code == 200
    assert viewer.get('/api/auth/me').status_code == 401
    assert viewer.post('/api/auth/login', json={'username': 'viewer', 'password': PASSWORD}).status_code == 200
    assert viewer.get('/api/auth/me').json()['role'] == 'viewer'


def test_inactive_and_code_not_reused():
    client = signed()
    first = seed(client)
    first['active'] = False
    assert client.put('/api/staff/E-001', json=first).status_code == 200
    data = client.get('/api/workspace?identity=code').json()['workspace']
    assert client.put('/api/workspace?identity=code', json={'workspace': data, 'generate': True}).json()['result']['status'] == 'infeasible'
    data['workers'] = []
    assert client.put('/api/workspace?identity=code', json={'workspace': data}).status_code == 200
    first.pop('code')
    first['active'] = True
    assert client.post('/api/staff', json=first).json()['code'] == 'E-002'


def test_direct_schedule_aliases_and_inactive():
    from app.workspace import Workspace
    client = signed()
    first = seed(client)
    payload = Workspace.model_validate(workspace()).payload()
    code_result = client.post('/api/schedules/solve?identity=code', json=payload).json()
    assert code_result['assignments'][0]['worker_ids'] == ['E-001']
    assert client.post('/api/schedules/save', json=payload).status_code == 200
    assert client.get('/api/schedules/latest?identity=code').json()['result'] == code_result
    assert client.get('/api/schedules/latest').json()['result']['assignments'][0]['worker_ids'] == ['測試員工']
    first['active'] = False
    assert client.put('/api/staff/E-001', json=first).status_code == 200
    assert client.post('/api/schedules/solve', json=payload).json()['status'] == 'infeasible'


def test_parallel_creates_keep_unique_codes():
    from concurrent.futures import ThreadPoolExecutor
    client = signed()
    first = seed(client)
    def create(_):
        return client.post('/api/staff', json={**first, 'code': None})
    with ThreadPoolExecutor(max_workers=4) as pool:
        responses = list(pool.map(create, range(4)))
    assert all(r.status_code == 201 for r in responses)
    assert {r.json()['code'] for r in responses} == {'E-002', 'E-003', 'E-004', 'E-005'}


def test_skill_levels_and_history_snapshot():
    client = signed()
    first = seed(client)
    for level in ['未具備', '學習中', '可獨立', '可帶人']:
        first['skills'] = {'收銀': level}
        assert client.put('/api/staff/E-001', json=first).json()['skills']['收銀'] == level
    history = client.get('/api/staff/E-001/history').json()['items']
    assert history[0]['changes']['skills'] == {'before': {'收銀': '可獨立'}, 'after': {'收銀': '可帶人'}}
    # 讀取後修改職別並保存，不得覆寫伺服器記錄的最後登入時間。
    first.update(account_username='manager', account_status='active')
    assert client.put('/api/staff/E-001', json=first).status_code == 200
    assert client.post('/api/auth/login', json={'username': 'manager', 'password': PASSWORD}).status_code == 200
    client.headers['X-CSRF-Token'] = client.get('/api/auth/me').json()['csrf']
    latest = client.get('/api/staff/E-001').json()
    assert latest['last_login_at'] is not None
    first['role'] = '兼職'
    assert client.put('/api/staff/E-001', json=first).json()['last_login_at'] == latest['last_login_at']
    assert client.get('/api/auth/me').json()['role'] == 'manager'


def database_snapshot():
    with auth.database() as db:
        return {table: [tuple(row) for row in db.execute(f'SELECT * FROM {table} ORDER BY rowid')]
                for table in ('staff', 'staff_history', 'workspace', 'schedules', 'sessions')}


@pytest.mark.parametrize('linked', [False, True])
def test_cannot_disable_self_atomic(linked):
    client = signed()
    first = seed(client)
    if linked:
        first.update(account_username='manager', account_status='active')
        assert client.put('/api/staff/E-001', json=first).status_code == 200
    before = database_snapshot()
    response = client.put('/api/staff/E-001', json={**first, 'name': '不可保存', 'max': 1,
                                                'account_username': 'manager', 'account_status': 'disabled'})
    assert response.status_code == 422
    assert response.json() == {'error': '不可停用目前登入者自己的帳號。'}
    assert database_snapshot() == before
    assert client.get('/api/auth/me').status_code == 200


@pytest.mark.parametrize('other_disabled', [False, True])
def test_last_login_manager_atomic(other_disabled):
    # HTTP 管理者不能停用自己；直接測試同一交易規則，獨立驗證最後管理者防線。
    from app import staff
    client = signed()
    first = seed(client)
    if other_disabled:
        auth.create_user('other', 'manager', PASSWORD)
        assert client.post('/api/staff', json={**first, 'code': None, 'name': '已停用管理者', 'max': 5,
            'account_username': 'other', 'account_status': 'disabled'}).status_code == 201
    before = database_snapshot()
    value = staff.StaffInput.model_validate({**first, 'name': '不可保存', 'max': 1,
        'account_username': 'manager', 'account_status': 'disabled'})
    with pytest.raises(staff.AccountDisableError, match='不可停用最後一個可登入的管理者帳號。'):
        with auth.database() as db:
            db.execute('BEGIN IMMEDIATE')
            staff.update_staff(db, value, first['code'], '其他操作者')
    assert database_snapshot() == before


@pytest.mark.parametrize('linked', [False, True])
def test_disable_other_manager_with_login_manager_remaining(linked):
    client = signed()
    auth.create_user('other', 'manager', PASSWORD)
    other = TestClient(app)
    assert other.post('/api/auth/login', json={'username': 'other', 'password': PASSWORD}).status_code == 200
    first = seed(client)
    if linked:
        assert client.post('/api/staff', json={**first, 'code': None, 'name': '登入管理者', 'max': 5,
            'account_username': 'manager', 'account_status': 'active'}).status_code == 201
    first.update(account_username='other', account_status='active')
    assert client.put('/api/staff/E-001', json=first).status_code == 200
    first['account_status'] = 'disabled'
    assert client.put('/api/staff/E-001', json=first).status_code == 200
    assert other.get('/api/auth/me').status_code == 401
    assert other.post('/api/auth/login', json={'username': 'other', 'password': PASSWORD}).status_code == 401
    assert client.get('/api/auth/me').status_code == 200


@pytest.mark.parametrize('active', [True, False])
def test_removed_same_name_does_not_break_code_identity(active):
    from app.workspace import Workspace
    client = signed()
    seed(client)
    assert client.put('/api/workspace', json={'workspace': {**workspace(), 'workers': []}}).status_code == 200
    assert client.put('/api/workspace', json={'workspace': workspace()}).status_code == 200
    current = client.get('/api/workspace?identity=code').json()['workspace']['workers'][0]
    assert current['code'] == 'E-002'
    if not active:
        profile = client.get('/api/staff/E-002').json()
        assert client.put('/api/staff/E-002', json={**profile, 'active': False}).status_code == 200
    # 舊介面仍以畫面上的姓名送出，須對到目前工作區的編號，而不是當成外部識別。
    payload = Workspace.model_validate(workspace()).payload()
    result = client.post('/api/schedules/solve?identity=code', json=payload).json()
    if not active:
        assert result['status'] == 'infeasible'
        return
    assert result['assignments'][0]['worker_ids'] == ['E-002']
    assert client.post('/api/schedules/save', json=payload).status_code == 200
    saved = client.get('/api/schedules/latest?identity=code').json()
    assert [w['id'] for w in saved['payload']['workers']] == ['E-002']
    assert saved['result'] == result
    legacy = client.get('/api/schedules/latest').json()
    assert [w['id'] for w in legacy['payload']['workers']] == ['測試員工']
    assert legacy['result']['assignments'][0]['worker_ids'] == ['測試員工']


@pytest.mark.parametrize('names,current', [
    # 審查案例：已移出 E-001 的相容姓名與目前 E-003 的本名相同。
    (['小王', '小王', '小王（E-001）', '小王（E-001）'], ['E-002', 'E-003']),
    # 目前員工編號較小：反向對照原本會被後面的已移出者覆蓋。
    (['小王（E-003）', '小王', '小王', '小王（E-003）'], ['E-001', 'E-002']),
    # 本名剛好是他人編號，或退回編號後仍與目前員工的本名相同。
    (['小王', '小王（E-001）', 'E-001', '小王', '小王（E-001）'], ['E-002', 'E-003']),
    (['小王', 'E-001', 'E-001（已移出）', '小王（E-001）', '小王', '小王（E-001）'], ['E-002', 'E-003', 'E-004']),
    (['甲', 'E-001', '乙'], ['E-001', 'E-003']),
])
def test_merged_aliases_unique_and_reversible(names, current):
    from app import staff
    from app.workspace import Workspace
    client = signed()
    seed(client)
    base = client.get('/api/staff/E-001').json()
    assert client.put('/api/staff/E-001', json={**base, 'name': names[0]}).status_code == 200
    for name in names[1:]:
        assert client.post('/api/staff', json={**base, 'code': None, 'name': name}).status_code == 201
    data = client.get('/api/workspace?identity=code').json()['workspace']
    data['workers'] = [w for w in data['workers'] if w['code'] in current]
    assert client.put('/api/workspace?identity=code', json={'workspace': data}).status_code == 200
    shown = {w['name'] for w in client.get('/api/workspace').json()['workspace']['workers']}
    with auth.database() as db:
        mapping = staff.current_aliases(db)
    assert len(mapping) == len(names) == len(set(mapping.values()))
    # 目前員工沿用工作區畫面上的姓名；已移出者讓位，也不冒用他人編號。
    assert {mapping[code] for code in current} == shown
    assert all(mapping[code] not in mapping or mapping[code] == code for code in mapping if code not in current)
    # 每位目前員工以畫面姓名送出，都要排到自己的編號，存檔後再讀回同一個姓名。
    legacy = client.get('/api/workspace').json()['workspace']
    payload = Workspace.model_validate(legacy).payload()
    for code in current:
        label = mapping[code]
        one = {**payload, 'workers': [w for w in payload['workers'] if w['id'] == label]}
        solved = client.post('/api/schedules/solve?identity=code', json=one).json()
        assert {i for a in solved['assignments'] for i in a['worker_ids']} == {code}
        assert client.post('/api/schedules/save', json=one).status_code == 200
        assert [w['id'] for w in client.get('/api/schedules/latest').json()['payload']['workers']] == [label]
