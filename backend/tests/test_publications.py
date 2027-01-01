"""SHIFT-S030：真實 SQLite 發布版本、重送、通知與授權。"""
import json
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from app import auth, publications, staff
from app.main import app
from test_auth import signed, PASSWORD
from test_staff import seed

BASE = '/api/publications/2026-12-07'

@pytest.fixture
def clients():
    manager, employee = signed(), signed('viewer')
    person = seed(manager)
    person.update(account_username='viewer', account_status='active')
    assert manager.put('/api/staff/' + person['code'], json=person).status_code == 200
    return manager, employee, person


def test_confirmed_policy_publishes_through_real_http(clients):
    manager, _, _ = clients
    response = manager.post(BASE, json=draft(manager))
    assert response.status_code == 200
    assert '勞動法規' in response.json()['limitations'][0]
    spec = json.loads(Path('contracts/openapi.json').read_text())
    schema = spec['components']['schemas']['Publication']
    assert set(response.json()) == set(schema['required']) == set(schema['properties'])


def draft(manager, source='workspace'):
    r = manager.get(BASE + '/draft', params={'source': source})
    assert r.status_code == 200, r.text
    d = r.json()
    value = {'source': source, 'revision': d['revision'], 'expected_version': d['latest_version']}
    if d['check']['confirm_token']:
        value['confirm_token'] = d['check']['confirm_token']
    return value


def test_versions_retry_modification_and_read(clients):
    manager, employee, person = clients
    body = draft(manager)
    first = manager.post(BASE, json=body).json()
    assert first['version'] == 1
    assert first['recipients'] == [{'code': person['code'], 'status': 'recorded', 'read_at': None}]
    assert manager.post(BASE, json=body).json() == first
    assert manager.post(BASE, json=draft(manager)).json() == first
    inbox = employee.get('/api/notifications').json()['items']
    assert len(inbox) == 1 and inbox[0]['channel'] == 'in_app'
    url = f"/api/notifications/{inbox[0]['id']}/read"
    receipt = employee.put(url).json()
    assert receipt['read_at'] is not None
    assert employee.put(url).json() == receipt
    assert manager.get(BASE + '/versions/1').json()['recipients'][0]['read_at'] == receipt['read_at']
    data = manager.get('/api/workspace?identity=code').json()['workspace']
    data['demand']['2026-12-08_早班'] = 1
    assert manager.put('/api/workspace?identity=code', json={'workspace': data}).status_code == 200
    assert manager.get(BASE + '/draft?source=workspace').status_code == 409
    assert manager.get(BASE + '/versions/1').json()['snapshot'] == first['snapshot']
    assert manager.post(BASE, json=body).json()['version'] == 1
    manager.put('/api/workspace?identity=code', json={'workspace': data, 'generate': True})
    assert manager.post(BASE, json=draft(manager)).json()['version'] == 2
    assert [v['version'] for v in manager.get(BASE).json()['items']] == [2, 1]
    assert len(employee.get('/api/notifications').json()['items']) == 2
    assert manager.get('/api/publications/2026-12-14').json() == {'items': []}


def test_stale_draft_and_conflicting_version(clients):
    manager, _, _ = clients
    old = draft(manager)
    data = manager.get('/api/workspace?identity=code').json()['workspace']
    data['types'][0]['time'] = '08:00–16:00'
    manager.put('/api/workspace?identity=code', json={'workspace': data, 'generate': True})
    assert manager.post(BASE, json=old).status_code == 409
    body = draft(manager)
    assert manager.post(BASE, json=body).json()['version'] == 1
    assert manager.post(BASE, json=old).status_code == 409
    assert manager.post(BASE, json={**body, 'expected_version': 2}).status_code == 409
    assert manager.get(BASE + '/versions/2').status_code == 404


def test_unlinked_same_name_isolation_and_no_backfill(clients):
    manager, employee, person = clients
    other = manager.post('/api/staff', json={**person, 'code': None, 'account_username': None, 'account_status': 'unlinked'}).json()
    data = manager.get('/api/workspace?identity=code').json()['workspace']
    manager.put('/api/workspace?identity=code', json={'workspace': data, 'generate': True})
    first = manager.post(BASE, json=draft(manager)).json()
    assert {r['code']: r['status'] for r in first['recipients']} == {person['code']: 'recorded', other['code']: 'unavailable'}
    assert len({w['code'] for w in first['snapshot']['workers']}) == 2
    auth.create_user('second', 'viewer', PASSWORD)
    other.update(account_username='second', account_status='active')
    manager.put('/api/staff/' + other['code'], json=other)
    second = TestClient(app)
    second.post('/api/auth/login', json={'username': 'second', 'password': PASSWORD})
    second.headers['X-CSRF-Token'] = second.get('/api/auth/me').json()['csrf']
    assert second.get('/api/notifications').json()['items'] == []
    nid = employee.get('/api/notifications').json()['items'][0]['id']
    assert second.put(f'/api/notifications/{nid}/read').status_code == 404
    person['account_status'] = 'disabled'
    manager.put('/api/staff/' + person['code'], json=person)
    assert employee.get('/api/notifications').status_code == 401
    assert employee.get(BASE + '/mine').status_code == 401


def test_permissions_csrf_origin_and_limits(clients):
    manager, employee, _ = clients
    body = draft(manager)
    for method, path, kw in [('get', BASE, {}), ('get', BASE + '/draft?source=workspace', {}), ('get', BASE + '/versions/1', {}), ('post', BASE, {'json': body})]:
        assert TestClient(app).request(method, path, **kw).status_code == 401
        assert employee.request(method, path, **kw).status_code == 403
    assert TestClient(app).get('/api/notifications').status_code == 401
    assert manager.get('/api/notifications').status_code == 403
    assert employee.put('/api/notifications/999/read').status_code == 404
    for identifier in ['bad', '0', '-1']:
        response = employee.put('/api/notifications/' + identifier + '/read')
        assert response.status_code == 422 and set(response.json()) == {'error'}
        response = manager.get(BASE + '/versions/' + identifier)
        assert response.status_code == 422 and set(response.json()) == {'error'}
    for value in [{}, {**body, 'expected_version': True}, {**body, 'expected_version': -1}, {**body, 'revision': 'bad'}, {**body, 'source': 'fake'}, {**body, 'push': True}]:
        assert manager.post(BASE, json=value).status_code == 422
    for week in ['bad', '20260230', '9999-12-31']:
        assert manager.get('/api/publications/' + week + '/draft?source=workspace').status_code == 422
    assert manager.get(BASE + '/draft?source=fake').status_code == 422
    assert manager.post(BASE, content='{').status_code == 422
    assert manager.post(BASE, content='x' * (128 * 1024 + 1)).status_code == 413
    csrf = manager.headers.pop('X-CSRF-Token')
    assert manager.post(BASE, json=body).status_code == 403
    manager.headers['X-CSRF-Token'] = csrf
    manager.headers['Origin'] = 'https://invalid.example'
    assert manager.post(BASE, json=body).status_code == 403
    del manager.headers['Origin']
    assert manager.get(BASE).headers['cache-control'] == 'no-store'
    app.state.write_limiter.hits.clear()
    for _ in range(60):
        assert manager.post(BASE, json=body).status_code == 200
    assert manager.post(BASE, json=body).status_code == 429


def test_saved_source_and_unknown_employee(clients):
    manager, _, _ = clients
    assert manager.get(BASE + '/draft?source=saved').status_code == 409
    with auth.database() as db:
        data, result = staff.migrate(db)
        payload = staff.scheduling_payload(db, data)
        db.execute('INSERT INTO schedules VALUES (1,?,?)', (json.dumps(payload), json.dumps(result)))
    first = manager.post(BASE, json=draft(manager, 'saved')).json()
    assert first['snapshot']['source'] == 'saved' and first['snapshot']['types'] == []
    assert manager.get('/api/schedules/latest?identity=code').json()['result'] == first['snapshot']['result']
    payload['workers'][0]['id'] = 'unknown'
    with auth.database() as db:
        db.execute('UPDATE schedules SET payload=?', (json.dumps(payload),))
    assert manager.get(BASE + '/draft?source=saved').status_code == 409


def test_concurrent_publish_and_atomic_failure(clients):
    manager, _, _ = clients
    value = publications.PublishWrite(**draft(manager))
    def publish(_):
        with auth.database() as db:
            db.execute('BEGIN IMMEDIATE')
            return publications.publish(db, publications.week_key('2026-12-07'), value, 'manager')
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(publish, range(8)))
    assert all(v == results[0] for v in results)
    with auth.database() as db:
        assert db.execute('SELECT count(*) FROM publications').fetchone()[0] == 1
        assert db.execute('SELECT count(*) FROM publication_recipients').fetchone()[0] == 1
        db.execute('DELETE FROM publication_recipients')
        db.execute('DELETE FROM publications')
        db.execute("CREATE TRIGGER fail_recipient AFTER INSERT ON publication_recipients BEGIN SELECT RAISE(ABORT, 'synthetic'); END")
    with pytest.raises(sqlite3.IntegrityError):
        publish(0)
    with auth.database() as db:
        assert db.execute('SELECT count(*) FROM publications').fetchone()[0] == 0
        assert db.execute('SELECT count(*) FROM publication_recipients').fetchone()[0] == 0


def test_demo_reset(clients, monkeypatch):
    from app import demo
    manager, _, _ = clients
    manager.post(BASE, json=draft(manager))
    monkeypatch.setenv('SHIFTFLOW_DEMO_MODE', 'true')
    monkeypatch.setenv('SHIFTFLOW_DEMO_PASSWORD', 'synthetic-demo-password')
    demo.reset()
    with auth.database() as db:
        assert db.execute('SELECT count(*) FROM publications').fetchone()[0] == 0
        assert db.execute('SELECT count(*) FROM publication_recipients').fetchone()[0] == 0


def test_contract_input_and_response_fields(clients):
    manager, employee, _ = clients
    spec = json.loads(Path('contracts/openapi.json').read_text())
    assert spec['components']['schemas']['PublishWrite'] == publications.PublishWrite.model_json_schema()
    manager.post(BASE, json=draft(manager))
    nid = employee.get('/api/notifications').json()['items'][0]['id']
    for path, url, method, client in [('/api/publications/{week_start}/draft', BASE + '/draft?source=workspace', 'get', manager), ('/api/publications/{week_start}', BASE, 'get', manager), ('/api/publications/{week_start}/versions/{version}', BASE + '/versions/1', 'get', manager), ('/api/publications/{week_start}/mine', BASE + '/mine', 'get', employee), ('/api/notifications', '/api/notifications', 'get', employee), ('/api/notifications/{notification_id}/read', f'/api/notifications/{nid}/read', 'put', employee)]:
        response = client.request(method, url)
        ref = spec['paths'][path][method]['responses']['200']['content']['application/json']['schema']['$ref']
        schema = spec['components']['schemas'][ref.split('/')[-1]]
        assert set(response.json()) == set(schema['properties']) == set(schema['required'])


@pytest.mark.parametrize('failure', ['infeasible', 'unknown', 'missing', 'coverage', 'unavailable', 'max', 'date', 'duplicate', 'daily'])
def test_invalid_saved_results_do_not_publish(clients, failure):
    manager, _, _ = clients
    with auth.database() as db:
        data, result = staff.migrate(db)
        payload = staff.scheduling_payload(db, data)
        if failure in ('infeasible', 'unknown'):
            result['status'] = failure
        elif failure == 'missing':
            result['assignments'].pop()
        elif failure == 'coverage':
            result['assignments'][0]['worker_ids'] = []
        elif failure == 'unavailable':
            payload['workers'][0]['available'] = []
        elif failure == 'max':
            payload['workers'][0]['max_shifts'] = 0
        elif failure == 'date':
            payload['shifts'][0]['date'] = '2026-12-06'
        elif failure == 'daily':
            second = {**payload['shifts'][0], 'id': 'same-day-second'}
            payload['shifts'].append(second)
            payload['workers'][0]['available'].append(second['id'])
            result['assignments'].append({**result['assignments'][0], 'shift_id': second['id']})
        else:
            code = payload['workers'][0]['id']
            payload['shifts'][0]['demand'] = 2
            result['assignments'][0]['worker_ids'] = [code, code]
        db.execute('INSERT INTO schedules VALUES (1,?,?)', (json.dumps(payload), json.dumps(result)))
    assert manager.get(BASE + '/draft?source=saved').status_code == 409
    assert manager.post(BASE, json={'source': 'saved', 'revision': '0' * 64, 'expected_version': 0}).status_code == 409
    with auth.database() as db:
        assert db.execute('SELECT count(*) FROM publications').fetchone()[0] == 0
        assert db.execute('SELECT count(*) FROM publication_recipients').fetchone()[0] == 0


def test_relinked_account_cannot_read_previous_employee_receipts(clients):
    manager, employee, person = clients
    manager.post(BASE, json=draft(manager))
    nid = employee.get('/api/notifications').json()['items'][0]['id']
    person.update(account_username=None, account_status='unlinked')
    manager.put('/api/staff/' + person['code'], json=person)
    assert employee.get('/api/notifications').status_code == 403
    other = manager.post('/api/staff', json={**person, 'code': None, 'account_username': 'viewer', 'account_status': 'active'}).json()
    assert other['code'] != person['code']
    assert employee.get('/api/notifications').json()['items'] == []
    assert employee.put(f'/api/notifications/{nid}/read').status_code == 404


def test_disabled_recipient_does_not_claim_delivery(clients):
    manager, _, person = clients
    person['account_status'] = 'disabled'
    manager.put('/api/staff/' + person['code'], json=person)
    first = manager.post(BASE, json=draft(manager)).json()
    assert first['recipients'] == [{'code': person['code'], 'status': 'unavailable', 'read_at': None}]
    assert 'phone' not in json.dumps(first) and 'password' not in json.dumps(first)


def test_own_latest_publication_isolation(clients):
    manager, employee, person = clients
    url = BASE + '/mine'
    assert TestClient(app).get(url).status_code == 401
    assert manager.get(url).status_code == 403
    assert employee.get(url).status_code == 404
    other = manager.post('/api/staff', json={**person, 'code': None, 'name': '其他員工', 'account_username': None, 'account_status': 'unlinked'}).json()
    codes = [person['code'], other['code']]
    shifts = [{'id': day + '_早班', 'date': day, 'demand': 1} for day in ['2026-12-07', '2026-12-08']]
    payload = {'workers': [{'id': c, 'max_shifts': 5, 'available': [s['id'] for s in shifts]} for c in codes], 'shifts': shifts}
    result = {'status': 'feasible', 'message': '', 'assignments': [{'shift_id': s['id'], 'date': s['date'], 'worker_ids': [c]} for s, c in zip(shifts, codes)]}
    with auth.database() as db:
        db.execute('INSERT INTO schedules VALUES (1,?,?)', (json.dumps(payload), json.dumps(result)))
    assert manager.post(BASE, json=draft(manager, 'saved')).status_code == 200
    own = employee.get(url).json()
    assert own['version'] == 1 and own['code'] == person['code']
    assert own['shifts'] == [{'id': shifts[0]['id'], 'date': shifts[0]['date']}]
    assert other['code'] not in json.dumps(own) and shifts[1]['id'] not in json.dumps(own)
    for a in result['assignments']:
        a['worker_ids'] = [other['code']]
    with auth.database() as db:
        db.execute('UPDATE schedules SET result=?', (json.dumps(result),))
    assert employee.get(url).json() == own
    assert manager.post(BASE, json=draft(manager, 'saved')).json()['version'] == 2
    assert employee.get(url).json()['shifts'] == []
    assert employee.get(url).json()['version'] == 2
    assert len(employee.get('/api/notifications').json()['items']) == 2
    assert employee.get(BASE + '/versions/1').status_code == 403
    assert employee.get('/api/publications/2026-12-14/mine').status_code == 404
    assert employee.get('/api/publications/bad/mine').status_code == 422
    payload['workers'] = payload['workers'][1:]
    with auth.database() as db:
        db.execute('UPDATE schedules SET payload=?', (json.dumps(payload),))
    assert manager.post(BASE, json=draft(manager, 'saved')).json()['version'] == 3
    assert employee.get(url).status_code == 404
    person.update(account_username=None, account_status='unlinked')
    manager.put('/api/staff/' + person['code'], json=person)
    assert employee.get(url).status_code == 403
    other.update(account_username='viewer', account_status='active')
    manager.put('/api/staff/' + other['code'], json=other)
    assert employee.get(url).json()['code'] == other['code']
    assert len(employee.get(url).json()['shifts']) == 2
    other['active'] = False
    manager.put('/api/staff/' + other['code'], json=other)
    assert employee.get(url).status_code == 403


def test_account_linked_after_publish_sees_schedule_without_backfill(clients):
    manager, employee, person = clients
    person.update(account_username=None, account_status='unlinked')
    manager.put('/api/staff/' + person['code'], json=person)
    manager.post(BASE, json=draft(manager))
    person.update(account_username='viewer', account_status='active')
    manager.put('/api/staff/' + person['code'], json=person)
    assert employee.get('/api/notifications').json() == {'items': [], 'weeks': ['2026-12-07']}
    assert employee.get(BASE + '/mine').json()['version'] == 1
    assert manager.get(BASE).json()['items'][0]['recipients'][0]['status'] == 'unavailable'


def test_outdated_version_cannot_be_acknowledged(clients):
    manager, employee, _ = clients
    body = draft(manager)
    assert manager.post(BASE, json=body).json()['latest_version'] == 1
    old = employee.get('/api/notifications').json()['items'][0]
    data = manager.get('/api/workspace?identity=code').json()['workspace']
    data['demand']['2026-12-08_早班'] = 1
    manager.put('/api/workspace?identity=code', json={'workspace': data, 'generate': True})
    manager.post(BASE, json=draft(manager))
    refused = employee.put(f"/api/notifications/{old['id']}/read")
    assert refused.status_code == 409 and '班表已更新' in refused.json()['error']
    assert manager.get(BASE + '/versions/1').json()['recipients'][0]['read_at'] is None
    # 重送舊請求會拿回舊版，但看得出已經有新版。
    replay = manager.post(BASE, json=body).json()
    assert (replay['version'], replay['latest_version']) == (1, 2)


def test_publication_keeps_what_the_manager_confirmed(clients):
    manager, _, _ = clients
    body = draft(manager)
    value = manager.post(BASE, json=body).json()
    assert bool(value['confirmed_items']) == ('confirm_token' in body)
    assert 'confirmed_items' not in value['snapshot']
