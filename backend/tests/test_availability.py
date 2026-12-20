"""SHIFT-S018：真實 SQLite 保存、權限、截止與契約。"""
import json
from datetime import datetime, timezone
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from app import auth, availability
from app.main import app
from test_auth import signed
from test_staff import seed

BASE = '/api/availability/2026-12-21'
DEADLINE = '2026-12-20T18:00:00+08:00'
SLOT = {'date': '2026-12-21', 'period': 'early'}


@pytest.fixture
def clients(monkeypatch):
    monkeypatch.setattr(availability, 'now', lambda: datetime(2026, 12, 20, 9, tzinfo=timezone.utc))
    manager, employee = signed(), signed('viewer')
    person = seed(manager)
    person.update(account_username='viewer', account_status='active')
    assert manager.put('/api/staff/' + person['code'], json=person).status_code == 200
    assert manager.put(BASE + '/window', json={'deadline': DEADLINE}).status_code == 200
    return manager, employee, person


def test_replace_empty_retry_and_persistence(clients):
    manager, employee, person = clients
    assert employee.get(BASE + '/me').json()['submitted'] is False
    value = {'slots': [SLOT, {'date': '2026-12-27', 'period': 'late'}]}
    first = employee.put(BASE + '/me', json=value)
    assert first.status_code == 200
    assert first.json()['submitted'] is True
    assert first.json()['code'] == person['code']
    assert employee.put(BASE + '/me', json={'slots': value['slots'][::-1]}).json() == first.json()
    with auth.database() as db:
        assert db.execute('SELECT count(*) FROM availabilities').fetchone()[0] == 1
    assert manager.get(BASE).json()['items'] == [{k: first.json()[k] for k in ('code', 'submitted', 'slots')}]
    assert employee.put(BASE + '/me', json={'slots': []}).json()['slots'] == []
    assert employee.get(BASE + '/me').json()['submitted'] is True
    assert employee.get('/api/availability/2026-12-28/me').json()['submitted'] is False


@pytest.mark.parametrize('instant,status', [('2026-12-20T09:59:59.999999+00:00', 200),
                                            ('2026-12-20T10:00:00+00:00', 403),
                                            ('2026-12-20T10:00:00.000001+00:00', 403)])
def test_deadline_boundary(clients, monkeypatch, instant, status):
    _, employee, _ = clients
    monkeypatch.setattr(availability, 'now', lambda: datetime.fromisoformat(instant))
    assert employee.put(BASE + '/me', json={'slots': []}).status_code == status
    assert employee.get(BASE + '/window').json()['open'] == (status == 200)


@pytest.mark.parametrize('value', [ {'slots': [SLOT, SLOT]}, {'slots': [{'date': '2026-12-20', 'period': 'early'}]},
    {'slots': [{'date': '2026-12-28', 'period': 'late'}]}, {'slots': [{'date': 'bad', 'period': 'early'}]},
    {'slots': [{'date': '2026-12-21', 'period': 'night'}]}, {'slots': [], 'code': 'E-002'},
    {'slots': [SLOT] * 22}, {'slots': None}, {'slots': [{'date': 1797800000, 'period': 'early'}]}, {} ])
def test_validation_preserves_saved(clients, value):
    _, employee, _ = clients
    saved = employee.put(BASE + '/me', json={'slots': [SLOT]}).json()
    response = employee.put(BASE + '/me', json=value)
    assert response.status_code == 422 and set(response.json()) == {'error'}
    assert employee.get(BASE + '/me').json() == saved


def test_permissions_and_identity(clients):
    manager, employee, person = clients
    assert TestClient(app).get(BASE + '/window').status_code == 401
    assert TestClient(app).put(BASE + '/me', json={'slots': []}).status_code == 401
    assert employee.get(BASE).status_code == 403
    assert employee.put(BASE + '/window', json={'deadline': DEADLINE}).status_code == 403
    assert manager.get(BASE + '/me').status_code == 403  # 沒有員工連結，不猜測身分
    assert manager.put(BASE + '/me', json={'slots': []}).status_code == 403
    assert employee.put(BASE + '/E-999', json={'slots': []}).status_code == 404
    assert employee.get('/api/staff').status_code == 403
    employee.headers['Origin'] = 'https://invalid.example'
    assert employee.put(BASE + '/me', json={'slots': []}).status_code == 403
    del employee.headers['Origin']
    csrf = employee.headers.pop('X-CSRF-Token')
    assert employee.put(BASE + '/me', json={'slots': []}).status_code == 403
    employee.headers['X-CSRF-Token'] = csrf
    person['account_status'] = 'disabled'
    assert manager.put('/api/staff/' + person['code'], json=person).status_code == 200
    assert employee.get(BASE + '/me').status_code == 401


def test_unconfigured_invalid_window_and_limits(clients):
    manager, employee, _ = clients
    other = '/api/availability/2026-12-28'
    assert employee.get(other + '/window').json() == {'week_start': '2026-12-28', 'deadline': None, 'open': False}
    assert employee.put(other + '/me', json={'slots': []}).status_code == 403
    for deadline in ['2026-12-20T18:00:00', 'bad', None, 1797760800, '1797760800']:
        assert manager.put(BASE + '/window', json={'deadline': deadline}).status_code == 422
    assert employee.get(BASE + '/window').json()['deadline'] == DEADLINE
    for week in ['2026-02-30', '9999-12-31', '20261221', 'bad']:
        assert employee.get('/api/availability/' + week + '/me').status_code == 422
    assert employee.put(BASE + '/me', content='{').status_code == 422
    assert employee.put(BASE + '/me', content='x' * (128 * 1024 + 1)).status_code == 413
    app.state.write_limiter.hits.clear()
    for _ in range(60):
        assert employee.put(BASE + '/me', json={'slots': []}).status_code == 200
    assert employee.put(BASE + '/me', json={'slots': []}).status_code == 429


def test_all_21_slots_and_other_employee(clients):
    manager, employee, person = clients
    slots = [{'date': f'2026-12-{day}', 'period': p} for day in range(21, 28) for p in ['early', 'mid', 'late']]
    assert employee.put(BASE + '/me', json={'slots': slots}).status_code == 200
    other = manager.post('/api/staff', json={**person, 'code': None, 'account_username': None, 'account_status': 'unlinked'}).json()
    items = manager.get(BASE).json()['items']
    assert len(items) == 2
    assert next(i for i in items if i['code'] == other['code'])['submitted'] is False
    assert employee.get(BASE + '/me').json()['code'] == person['code']
    assert 'no-store' in employee.get(BASE + '/me').headers['cache-control']


def test_availability_contract_models():
    spec = json.loads(Path('contracts/openapi.json').read_text())
    for model in [availability.AvailabilityWindow, availability.AvailabilityWrite, availability.AvailabilitySlot]:
        schema = model.model_json_schema(ref_template='#/components/schemas/{model}')
        schema.pop('$defs', None)
        assert spec['components']['schemas'][model.__name__] == schema


def test_closed_retry_preserves_saved_and_reconfigure(clients, monkeypatch):
    manager, employee, _ = clients
    first = employee.put(BASE + '/me', json={'slots': [SLOT]}).json()
    monkeypatch.setattr(availability, 'now', lambda: datetime(2026, 12, 20, 10, tzinfo=timezone.utc))
    for slots in [[SLOT], []]:
        assert employee.put(BASE + '/me', json={'slots': slots}).status_code == 403
    assert employee.get(BASE + '/me').json()['slots'] == first['slots']
    assert manager.put(BASE + '/window', json={'deadline': '2026-12-20T11:00:00Z'}).status_code == 200
    assert employee.get(BASE + '/me').json()['slots'] == first['slots']
    assert employee.put(BASE + '/me', json={'slots': []}).status_code == 200


def test_concurrent_identical_submit_is_single_row(clients):
    from concurrent.futures import ThreadPoolExecutor
    _, _, person = clients

    def submit(_):
        with auth.database() as db:
            db.execute('BEGIN IMMEDIATE')
            return availability.save(db, datetime(2026, 12, 21).date(), person['code'],
                                     availability.AvailabilityWrite(slots=[SLOT]))

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(submit, range(8)))
    assert all(r == results[0] for r in results)
    with auth.database() as db:
        assert db.execute('SELECT count(*) FROM availabilities').fetchone()[0] == 1


def test_storage_failure_rolls_back(clients):
    import sqlite3
    _, employee, _ = clients
    first = employee.put(BASE + '/me', json={'slots': [SLOT]}).json()
    with auth.database() as db:
        db.execute("CREATE TRIGGER fail_availability AFTER UPDATE ON availabilities BEGIN SELECT RAISE(ABORT, 'synthetic'); END")
    with pytest.raises(sqlite3.IntegrityError):
        employee.put(BASE + '/me', json={'slots': []})
    assert employee.get(BASE + '/me').json() == first


def test_second_linked_employee_isolated(clients):
    from test_auth import PASSWORD
    manager, employee, person = clients
    auth.create_user('second', 'viewer', PASSWORD)
    other = manager.post('/api/staff', json={**person, 'code': None, 'account_username': 'second'}).json()
    second = TestClient(app)
    assert second.post('/api/auth/login', json={'username': 'second', 'password': PASSWORD}).status_code == 200
    second.headers['X-CSRF-Token'] = second.get('/api/auth/me').json()['csrf']
    assert second.put(BASE + '/me', json={'slots': []}).json()['code'] == other['code']
    assert employee.get(BASE + '/me').json()['submitted'] is False
    assert employee.put(BASE + '/me', json={'slots': [SLOT], 'code': other['code']}).status_code == 422
    assert second.get(BASE + '/me').json()['slots'] == []


def test_demo_reset_clears_availability(clients, monkeypatch):
    from app import demo
    _, employee, _ = clients
    assert employee.put(BASE + '/me', json={'slots': []}).status_code == 200
    monkeypatch.setenv('SHIFTFLOW_DEMO_MODE', 'true')
    monkeypatch.setenv('SHIFTFLOW_DEMO_PASSWORD', 'synthetic-demo-password')
    demo.reset()
    with auth.database() as db:
        assert db.execute('SELECT count(*) FROM availability_windows').fetchone()[0] == 0
        assert db.execute('SELECT count(*) FROM availabilities').fetchone()[0] == 0


def test_response_and_operation_contract(clients):
    manager, employee, _ = clients
    spec = json.loads(Path('contracts/openapi.json').read_text())
    paths = spec['paths']
    for suffix, method, client, payload in [('/window', 'get', employee, None),
            ('/window', 'put', manager, {'deadline': DEADLINE}), ('/me', 'get', employee, None),
            ('/me', 'put', employee, {'slots': []}), ('', 'get', manager, None)]:
        operation = paths['/api/availability/{week_start}' + suffix][method]
        response = client.request(method, BASE + suffix, **({'json': payload} if payload else {}))
        assert response.status_code == 200
        name = operation['responses']['200']['content']['application/json']['schema']['$ref'].split('/')[-1]
        schema = spec['components']['schemas'][name]
        assert set(response.json()) == set(schema['properties']) == set(schema['required'])
        if payload:
            body = operation['requestBody']['content']['application/json']['schema']['$ref'].split('/')[-1]
            assert body == ('AvailabilityWindow' if suffix == '/window' else 'AvailabilityWrite')
