"""SHIFT-S020：員工報假的真實 SQLite 保存、權限、衝突、撤回、附件與契約。"""
import json
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from app import auth, leave
from app.main import app
from test_auth import signed
from test_staff import seed

BASE = '/api/leave-requests'
VALUE = {'kind': '特休', 'date': '2026-12-18', 'span': 'full', 'reason': '回南部參加婚禮。'}
JPEG = b'\xff\xd8\xff\xe0' + b'0' * 64
PNG = b'\x89PNG\r\n\x1a\n' + b'0' * 64
PDF = b'%PDF-1.7\n' + b'0' * 64


def upload(client, request_id, data=JPEG, content_type='image/jpeg', name='proof.jpg'):
    return client.post(f'{BASE}/{request_id}/attachments', params={'filename': name}, content=data, headers={'Content-Type': content_type})


@pytest.fixture
def clients():
    manager, employee = signed(), signed('viewer')
    person = seed(manager)
    person.update(account_username='viewer', account_status='active')
    assert manager.put('/api/staff/' + person['code'], json=person).status_code == 200
    return manager, employee, person


@pytest.fixture
def second(clients):
    """第二位已連結帳號的員工，用來驗證不能看到或動別人的申請。"""
    manager, _, person = clients
    auth.create_user('other', 'viewer', 'p' * 20)
    other = manager.post('/api/staff', json={**person, 'code': None, 'account_username': 'other', 'account_status': 'active'}).json()
    client = TestClient(app)
    assert client.post('/api/auth/login', json={'username': 'other', 'password': 'p' * 20}).status_code == 200
    client.headers['X-CSRF-Token'] = client.get('/api/auth/me').json()['csrf']
    return client, other


def test_create_read_list_and_persistence(clients):
    manager, employee, person = clients
    created = employee.post(BASE, json=VALUE)
    assert created.status_code == 201
    body = created.json()
    assert body['code'] == person['code'] and body['status'] == 'pending'
    assert {k: body[k] for k in VALUE} == VALUE
    assert body['attachments'] == [] and body['withdrawn_at'] is None
    assert employee.get(f"{BASE}/{body['id']}").json() == body
    assert employee.get(BASE).json() == {'items': [body], 'total': 1}
    assert manager.get(BASE).json()['items'] == [body]
    assert manager.get(f"{BASE}/{body['id']}").json() == body
    with auth.database() as db:
        assert db.execute('SELECT count(*) FROM leave_requests').fetchone()[0] == 1
    # 預設整天、說明可省略。
    minimal = employee.post(BASE, json={'kind': '事假', 'date': '2026-12-19'}).json()
    assert minimal['span'] == 'full' and minimal['reason'] == ''


@pytest.mark.parametrize('value', [
    {**VALUE, 'kind': '婚假'}, {**VALUE, 'span': 'night'}, {**VALUE, 'date': '2026-02-30'}, {**VALUE, 'date': 'bad'},
    {**VALUE, 'date': 1797800000}, {**VALUE, 'date': '1999-12-31'}, {**VALUE, 'reason': 'x' * 501},
    {**VALUE, 'code': 'E-002'}, {**VALUE, 'status': 'approved'}, {'date': VALUE['date']}, {'kind': '特休'}, [], None])
def test_create_validation(clients, value):
    _, employee, _ = clients
    response = employee.post(BASE, json=value)
    assert response.status_code == 422 and set(response.json()) == {'error'}
    assert employee.get(BASE).json()['total'] == 0


def test_invalid_body_and_limits(clients):
    _, employee, _ = clients
    assert employee.post(BASE, content='{').status_code == 422
    assert employee.post(BASE, content='x' * (128 * 1024 + 1)).status_code == 413
    app.state.write_limiter.hits.clear()
    for day in range(60):
        employee.post(BASE, json={**VALUE, 'date': f'2027-01-{day % 28 + 1:02d}'})
    assert employee.post(BASE, json=VALUE).status_code == 429


def test_overlap_rules(clients):
    _, employee, _ = clients
    assert employee.post(BASE, json=VALUE).status_code == 201
    assert employee.post(BASE, json=VALUE).status_code == 409
    assert employee.post(BASE, json={**VALUE, 'span': 'am'}).status_code == 409
    other_day = {**VALUE, 'date': '2026-12-19'}
    assert employee.post(BASE, json={**other_day, 'span': 'am'}).status_code == 201
    assert employee.post(BASE, json={**other_day, 'span': 'pm'}).status_code == 201
    assert employee.post(BASE, json={**other_day, 'span': 'pm'}).status_code == 409
    assert employee.post(BASE, json=other_day).status_code == 409


def test_withdraw_idempotent_and_frees_slot(clients):
    _, employee, _ = clients
    request_id = employee.post(BASE, json=VALUE).json()['id']
    first = employee.post(f'{BASE}/{request_id}/withdraw')
    assert first.status_code == 200 and first.json()['status'] == 'withdrawn' and first.json()['withdrawn_at']
    assert employee.post(f'{BASE}/{request_id}/withdraw').json() == first.json()
    assert employee.get(BASE + '?status=pending').json()['total'] == 0
    assert employee.get(BASE + '?status=withdrawn').json()['total'] == 1
    assert employee.post(BASE, json=VALUE).status_code == 201  # 撤回後同日可重新申請
    assert employee.post(f'{BASE}/999/withdraw').status_code == 404


def test_withdraw_blocked_when_not_pending(clients):
    _, employee, _ = clients
    request_id = employee.post(BASE, json=VALUE).json()['id']
    with auth.database() as db:  # 核准流程屬 SHIFT-S024；此處直接模擬狀態以驗證防護
        db.execute("UPDATE leave_requests SET status='approved'")
    response = employee.post(f'{BASE}/{request_id}/withdraw')
    assert response.status_code == 409
    assert employee.get(f'{BASE}/{request_id}').json()['status'] == 'approved'
    assert upload(employee, request_id).status_code == 409


def test_permissions_and_isolation(clients, second):
    manager, employee, _ = clients
    other, _ = second
    anonymous = TestClient(app)
    assert anonymous.get(BASE).status_code == 401 and anonymous.post(BASE, json=VALUE).status_code == 401
    assert manager.post(BASE, json=VALUE).status_code == 403  # 管理者未連結員工，不代送
    request_id = employee.post(BASE, json=VALUE).json()['id']
    assert other.get(f'{BASE}/{request_id}').status_code == 404
    assert other.post(f'{BASE}/{request_id}/withdraw').status_code == 404
    assert upload(other, request_id).status_code == 404
    assert other.get(BASE).json() == {'items': [], 'total': 0}
    assert other.get(BASE + '?code=E-001').status_code == 403
    assert manager.post(f'{BASE}/{request_id}/withdraw').status_code == 403
    assert upload(manager, request_id).status_code == 403
    assert manager.get(BASE + '?code=E-001').json()['total'] == 1
    assert manager.get(BASE + '?code=E-099').json()['total'] == 0
    employee.headers['Origin'] = 'https://invalid.example'
    assert employee.post(BASE, json={**VALUE, 'date': '2026-12-25'}).status_code == 403
    del employee.headers['Origin']
    csrf = employee.headers.pop('X-CSRF-Token')
    assert employee.post(f'{BASE}/{request_id}/withdraw').status_code == 403
    employee.headers['X-CSRF-Token'] = csrf
    assert 'no-store' in employee.get(BASE).headers['cache-control']


def test_disabled_account_loses_access(clients):
    manager, employee, person = clients
    employee.post(BASE, json=VALUE)
    person['account_status'] = 'disabled'
    assert manager.put('/api/staff/' + person['code'], json=person).status_code == 200
    assert employee.get(BASE).status_code == 401 and employee.post(BASE, json=VALUE).status_code == 401


def test_unlinked_viewer_cannot_use(clients):
    auth.create_user('stranger', 'viewer', 'p' * 20)
    client = TestClient(app)
    assert client.post('/api/auth/login', json={'username': 'stranger', 'password': 'p' * 20}).status_code == 200
    client.headers['X-CSRF-Token'] = client.get('/api/auth/me').json()['csrf']
    assert client.post(BASE, json=VALUE).status_code == 403 and client.get(BASE).status_code == 403


def test_filters(clients):
    manager, employee, _ = clients
    for day in ('2026-12-18', '2026-12-20', '2026-12-22'):
        employee.post(BASE, json={**VALUE, 'date': day})
    ids = [i['date'] for i in manager.get(BASE).json()['items']]
    assert ids == ['2026-12-22', '2026-12-20', '2026-12-18']
    assert [i['date'] for i in manager.get(BASE + '?date_from=2026-12-19&date_to=2026-12-21').json()['items']] == ['2026-12-20']
    for query in ('status=bogus', 'code=x', 'date_from=bad', 'date_to=2026-1-1'):
        assert manager.get(BASE + '?' + query).status_code == 422


def test_attachments_roundtrip_and_validation(clients):
    manager, employee, _ = clients
    request_id = employee.post(BASE, json={**VALUE, 'kind': '病假'}).json()['id']
    for data, kind, name in ((JPEG, 'image/jpeg', '就醫證明.jpg'), (PNG, 'image/png', 'a.png'), (PDF, 'application/pdf', 'b.pdf')):
        response = upload(employee, request_id, data, kind, name)
        assert response.status_code == 201 and response.json()['attachments'][-1]['filename'] == name
    body = employee.get(f'{BASE}/{request_id}').json()
    assert [a['size'] for a in body['attachments']] == [len(JPEG), len(PNG), len(PDF)]
    assert 'data' not in body['attachments'][0]
    for client in (employee, manager):
        got = client.get(f"{BASE}/{request_id}/attachments/{body['attachments'][0]['id']}")
        assert got.status_code == 200 and got.content == JPEG
        assert got.headers['content-type'] == 'image/jpeg' and got.headers['x-content-type-options'] == 'nosniff'
        assert got.headers['content-disposition'].startswith("attachment; filename*=UTF-8''")
        assert '%E5%B0%B1%E9%86%AB' in got.headers['content-disposition']
    assert employee.get(f'{BASE}/{request_id}/attachments/999').status_code == 404


@pytest.mark.parametrize('data,kind,status', [
    (b'', 'image/jpeg', 422), (PNG, 'image/jpeg', 415), (b'<html></html>', 'text/html', 415), (JPEG, 'application/octet-stream', 415),
    (JPEG, '', 415)])
def test_attachment_rejected(clients, data, kind, status):
    _, employee, _ = clients
    request_id = employee.post(BASE, json=VALUE).json()['id']
    assert upload(employee, request_id, data, kind).status_code == status
    assert employee.get(f'{BASE}/{request_id}').json()['attachments'] == []


def test_attachment_name_size_and_count(clients, monkeypatch):
    _, employee, _ = clients
    request_id = employee.post(BASE, json=VALUE).json()['id']
    for name in ('../x.jpg', 'a\\b.jpg', 'a\nb.jpg', 'x' * 121):
        assert upload(employee, request_id, name=name).status_code == 422
    assert employee.post(f'{BASE}/{request_id}/attachments', content=JPEG, headers={'Content-Type': 'image/jpeg'}).status_code == 422
    monkeypatch.setattr(leave, 'MAX_ATTACHMENT', 100)
    assert upload(employee, request_id, JPEG + b'0' * 100).status_code == 413
    assert upload(employee, request_id).status_code == 201
    monkeypatch.setattr(leave, 'MAX_ATTACHMENTS', 2)
    assert upload(employee, request_id).status_code == 201
    assert upload(employee, request_id).status_code == 409
    assert len(employee.get(f'{BASE}/{request_id}').json()['attachments']) == 2


def test_attachment_cannot_be_read_via_other_request(clients):
    _, employee, _ = clients
    first = employee.post(BASE, json=VALUE).json()['id']
    second_id = employee.post(BASE, json={**VALUE, 'date': '2026-12-19'}).json()['id']
    aid = upload(employee, first).json()['attachments'][0]['id']
    assert employee.get(f'{BASE}/{second_id}/attachments/{aid}').status_code == 404


def test_withdrawn_request_rejects_new_attachment_but_keeps_old(clients):
    _, employee, _ = clients
    request_id = employee.post(BASE, json=VALUE).json()['id']
    upload(employee, request_id)
    employee.post(f'{BASE}/{request_id}/withdraw')
    assert upload(employee, request_id).status_code == 409
    assert len(employee.get(f'{BASE}/{request_id}').json()['attachments']) == 1


def test_demo_reset_clears_leave_tables(monkeypatch):
    from app import demo
    monkeypatch.setenv('SHIFTFLOW_DEMO_MODE', 'true')
    monkeypatch.setenv('SHIFTFLOW_DEMO_PASSWORD', 'demo-password-for-tests')
    demo.reset()
    with auth.database() as db:
        db.execute("INSERT INTO leave_requests (code,kind,date,span,reason,status,created_at) VALUES ('E-001','特休','2026-12-18','full','','pending','t')")
        db.execute("INSERT INTO leave_attachments (request_id,filename,content_type,size,data,created_at) VALUES (1,'a.jpg','image/jpeg',3,x'ffd8ff','t')")
    demo.reset()
    with auth.database() as db:
        assert db.execute('SELECT count(*) FROM leave_requests').fetchone()[0] == 0
        assert db.execute('SELECT count(*) FROM leave_attachments').fetchone()[0] == 0


def test_leave_contract_models():
    spec = json.loads(Path('contracts/openapi.json').read_text())
    schema = leave.LeaveWrite.model_json_schema(ref_template='#/components/schemas/{model}')
    schema.pop('$defs', None)
    declared = spec['components']['schemas']['LeaveWrite']
    assert set(schema['properties']) == set(declared['properties'])
    assert schema.get('required') == declared.get('required')
    assert declared['properties']['kind']['enum'] == list(leave.KINDS)
    assert declared['properties']['span']['enum'] == list(leave.SPANS)
    assert declared['properties']['reason']['maxLength'] == 500


def fill(rows):
    """直接寫入大量申請；經 API 逐筆建立會先碰到寫入限流。"""
    with auth.database() as db:
        db.executemany('INSERT INTO leave_requests (code,kind,date,span,reason,status,created_at) VALUES (?,?,?,?,?,?,?)',
                       [(code, '特休', day, 'full', '', status, 't') for code, day, status in rows])


def test_listing_reports_real_total_and_pages_through_everything(clients):
    manager, _, person = clients
    # 同一天有多筆，排序必須再以編號決定，翻頁才不會重複或遺漏。
    fill([(person['code'], f'2026-12-{n % 3 + 1:02d}', 'pending') for n in range(501)])
    first = manager.get(BASE).json()
    assert first['total'] == 501 and len(first['items']) == 500
    rest = manager.get(BASE + '?offset=500').json()
    assert rest['total'] == 501 and len(rest['items']) == 1
    whole = [(i['date'], i['id']) for i in first['items'] + rest['items']]
    assert len(set(whole)) == 501 and whole == sorted(whole, reverse=True)
    paged = []
    for offset in range(0, 501, 200):
        page = manager.get(f'{BASE}?limit=200&offset={offset}').json()
        assert page['total'] == 501
        paged += [(i['date'], i['id']) for i in page['items']]
    assert paged == whole
    assert manager.get(BASE + '?offset=501').json() == {'items': [], 'total': 501}


def test_listing_total_follows_filters_and_identity(clients, second):
    manager, employee, person = clients
    _, other = second
    fill([(person['code'], f'2026-12-{n + 1:02d}', 'pending' if n % 2 else 'withdrawn') for n in range(10)])
    fill([(other['code'], '2026-12-05', 'pending')] * 3)
    assert manager.get(BASE + '?limit=2').json()['total'] == 13
    page = manager.get(f"{BASE}?limit=2&status=pending&code={person['code']}&date_from=2026-12-03").json()
    assert page['total'] == 4 and [i['date'] for i in page['items']] == ['2026-12-10', '2026-12-08']
    # 員工的總數只算本人，不透露他人申請的筆數。
    own = employee.get(BASE + '?limit=2').json()
    assert own['total'] == 10 and {i['code'] for i in own['items']} == {person['code']}


@pytest.mark.parametrize('query', ['limit=0', 'limit=501', 'limit=-1', 'limit=x', 'offset=-1', 'offset=x', 'offset=' + '9' * 30])
def test_listing_rejects_invalid_paging(clients, query):
    manager, _, _ = clients
    assert manager.get(BASE + '?' + query).status_code == 422


def test_listing_contract_paging():
    spec = json.loads(Path('contracts/openapi.json').read_text())
    declared = {p['name']: p['schema'] for p in spec['paths'][BASE]['get']['parameters']}
    actual = {p['name']: p['schema'] for p in app.openapi()['paths'][BASE]['get']['parameters']}
    assert set(declared) == set(actual)
    assert declared['limit'] == {'type': 'integer', 'minimum': 1, 'maximum': leave.MAX_PAGE, 'default': leave.MAX_PAGE}
    for name in ('limit', 'offset'):
        assert declared[name] == {k: v for k, v in actual[name].items() if k != 'title'}
