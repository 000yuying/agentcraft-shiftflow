"""SHIFT-S022：員工打卡的真實 SQLite 寫入、班表比對、權限與契約。"""
import json
from datetime import datetime, timezone
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from app import attendance, auth, demo
from app.main import app
from test_auth import signed
from test_staff import seed

DAY = '2026-12-07'  # 週一；早班 07:00–15:00、晚班 23:00–07:00
Z = timezone.utc


def at(text):
    """臺灣時間字串轉為 UTC 時刻。"""
    return datetime.fromisoformat(text + '+08:00').astimezone(Z)


@pytest.fixture
def world(monkeypatch):
    clock = {'now': at('2026-12-07 06:00')}
    monkeypatch.setattr(attendance, 'now', lambda: clock['now'])
    manager, employee = signed(), signed('viewer')
    data = {'start': DAY, 'workers': [{'name': '打卡員工', 'max': 5, 'types': ['早班', '晚班'], 'days': [0, 1, 2]}],
            'types': [{'name': '早班', 'time': '07:00–15:00', 'color': 'amber'}, {'name': '晚班', 'time': '23:00–07:00', 'color': 'late'}],
            'demand': {f'{DAY}_早班': 1}}
    assert manager.put('/api/workspace', json={'workspace': data}).status_code == 200
    person = manager.get('/api/staff').json()['items'][0]
    person.update(account_username='viewer', account_status='active')
    assert manager.put('/api/staff/' + person['code'], json=person).status_code == 200
    code = person['code']
    result = {'status': 'feasible', 'assignments': [
        {'shift_id': f'{DAY}_早班', 'date': DAY, 'worker_ids': [code]},
        {'shift_id': f'{DAY}_晚班', 'date': DAY, 'worker_ids': [code]}]}
    with auth.database() as db:
        db.execute('UPDATE workspace SET result=? WHERE id=1', (json.dumps(result),))
    return manager, employee, code, clock


def punch(client, clock, when, kind, **extra):
    clock['now'] = at(when)
    return client.post('/api/attendance/punch', json={'kind': kind, **extra})


def test_on_time_and_late_and_early_leave(world):
    manager, employee, code, clock = world
    first = punch(employee, clock, '2026-12-07 06:52', 'in')
    assert first.status_code == 201
    body = first.json()
    assert body['status'] == 'in_progress' and body['arrived_early_minutes'] == 8 and body['late_minutes'] == 0
    assert body['shift']['type'] == '早班' and body['shift']['start'] == '2026-12-07T07:00:00+08:00'
    assert employee.get('/api/attendance/me').json()['state'] == 'working'
    done = punch(employee, clock, '2026-12-07 15:04', 'out').json()
    assert done['status'] == 'normal' and done['worked_minutes'] == 492 and done['id'] == body['id']
    assert employee.get('/api/attendance/me').json()['state'] == 'idle'


@pytest.mark.parametrize('arrive,leave,status,late,early', [
    ('06:59:59', '15:00', 'normal', 0, 0), ('07:06', '15:00', 'late', 6, 0), ('07:00:59', '15:00', 'normal', 0, 0),
    ('07:00', '14:50', 'early_leave', 0, 10), ('07:30', '14:00', 'late_and_early_leave', 30, 60)])
def test_comparison_boundaries(world, arrive, leave, status, late, early):
    _, employee, _, clock = world
    day = '2026-12-07 '
    assert punch(employee, clock, day + arrive, 'in').status_code == 201
    result = punch(employee, clock, day + leave, 'out').json()
    assert (result['status'], result['late_minutes'], result['early_leave_minutes']) == (status, late, early)


def test_overnight_shift_pairs_across_midnight(world):
    _, employee, _, clock = world
    assert punch(employee, clock, '2026-12-07 22:55', 'in').json()['shift']['type'] == '晚班'
    result = punch(employee, clock, '2026-12-08 07:02', 'out').json()
    assert result['status'] == 'normal' and result['shift']['end'] == '2026-12-08T07:00:00+08:00'


def test_sequence_conflicts_and_unscheduled(world):
    _, employee, _, clock = world
    assert punch(employee, clock, '2026-12-07 06:55', 'out').status_code == 409
    assert punch(employee, clock, '2026-12-07 06:55', 'in').status_code == 201
    again = punch(employee, clock, '2026-12-07 06:56', 'in')
    assert again.status_code == 409 and set(again.json()) == {'error'}
    assert punch(employee, clock, '2026-12-07 15:00', 'out').status_code == 201
    assert punch(employee, clock, '2026-12-07 15:01', 'out').status_code == 409
    # 15:00～20:00 之間沒有對應班別：仍記錄但標為未排班
    extra = punch(employee, clock, '2026-12-07 19:00', 'in').json()
    assert extra['status'] == 'unscheduled' and extra['shift'] is None


def test_missing_out_and_missing_schedule(world):
    _, employee, _, clock = world
    punch(employee, clock, '2026-12-07 06:55', 'in')
    clock['now'] = at('2026-12-07 15:30')
    assert employee.get('/api/attendance/me').json()['items'][0]['status'] == 'missing_out'
    with auth.database() as db:
        db.execute('UPDATE workspace SET result=NULL WHERE id=1')
    assert employee.get('/api/attendance/me').json()['next_shift'] is None


def test_offline_client_time_rules(world):
    _, employee, _, clock = world
    clock['now'] = at('2026-12-07 14:32')
    ok = employee.post('/api/attendance/punch', json={'kind': 'in', 'client_time': '2026-12-07T14:05:00+08:00'})
    assert ok.status_code == 201 and ok.json()['in_at'] == '2026-12-07T14:05:00+08:00' and ok.json()['offline'] is True
    assert employee.post('/api/attendance/punch', json={'kind': 'out', 'client_time': '2026-12-07T14:04:00+08:00'}).status_code == 422
    assert employee.post('/api/attendance/punch', json={'kind': 'out', 'client_time': '2026-12-07T14:40:00+08:00'}).status_code == 422
    assert employee.post('/api/attendance/punch', json={'kind': 'out', 'client_time': '2026-12-06T10:00:00+08:00'}).status_code == 422
    assert employee.post('/api/attendance/punch', json={'kind': 'out', 'client_time': '2026-12-07T14:30:00'}).status_code == 422
    assert employee.post('/api/attendance/punch', json={'kind': 'out', 'client_time': '2026-12-07T14:30:00+08:00'}).json()['offline'] is True


@pytest.mark.parametrize('body', [{}, {'kind': 'break'}, {'kind': 'in', 'extra': 1}, {'kind': 'in', 'client_time': 'bad'}, {'kind': None}, []])
def test_invalid_body_writes_nothing(world, body):
    _, employee, _, _ = world
    response = employee.post('/api/attendance/punch', json=body)
    assert response.status_code == 422 and set(response.json()) == {'error'}
    with auth.database() as db:
        assert db.execute('SELECT count(*) FROM punches').fetchone()[0] == 0


def test_permissions_identity_and_disabled(world):
    manager, employee, code, clock = world
    assert TestClient(app).post('/api/attendance/punch', json={'kind': 'in'}).status_code == 401
    assert TestClient(app).get('/api/attendance/me').status_code == 401
    assert TestClient(app).get('/api/attendance').status_code == 401
    # manager 帳號未連結員工，不能替別人打卡
    assert manager.post('/api/attendance/punch', json={'kind': 'in'}).status_code == 403
    assert manager.get('/api/attendance/me').status_code == 403
    assert employee.get('/api/attendance').status_code == 403
    no_csrf = TestClient(app, cookies=employee.cookies)
    assert no_csrf.post('/api/attendance/punch', json={'kind': 'in'}).status_code == 403
    person = manager.get('/api/staff/' + code).json()
    person['active'] = False
    assert manager.put('/api/staff/' + code, json=person).status_code == 200
    assert employee.post('/api/attendance/punch', json={'kind': 'in'}).status_code == 403


def test_me_range_validation_and_isolation(world):
    manager, employee, code, clock = world
    punch(employee, clock, '2026-12-07 06:55', 'in')
    for query in ('from=2026-12-08&to=2026-12-07', 'from=bad', 'to=2026-13-01', 'from=2026-01-01&to=2026-12-31'):
        assert employee.get('/api/attendance/me?' + query).status_code == 422
    assert len(employee.get('/api/attendance/me?from=2026-12-07&to=2026-12-07').json()['items']) == 1
    assert employee.get('/api/attendance/me?from=2026-12-08&to=2026-12-09').json()['items'] == []
    # 另一位員工看不到這筆
    other = manager.post('/api/staff', json={**manager.get('/api/staff/' + code).json(), 'code': None, 'account_username': None, 'account_status': 'unlinked'}).json()
    with auth.database() as db:
        assert db.execute('SELECT count(*) FROM punches WHERE code=?', (other['code'],)).fetchone()[0] == 0


def test_manager_daily_comparison(world):
    manager, employee, code, clock = world
    clock['now'] = at('2026-12-07 06:30')
    rows = manager.get(f'/api/attendance?date={DAY}').json()['items']
    assert [(r['shift']['type'], r['status']) for r in rows] == [('早班', 'upcoming'), ('晚班', 'upcoming')]
    punch(employee, clock, '2026-12-07 07:06', 'in')
    clock['now'] = at('2026-12-07 23:30')
    rows = manager.get(f'/api/attendance?date={DAY}').json()['items']
    assert [(r['shift']['type'], r['status'], r['late_minutes'], r['name']) for r in rows] == [('早班', 'missing_out', 6, '打卡員工'), ('晚班', 'no_punch', 0, '打卡員工')]
    assert manager.get('/api/attendance?date=2026-12-09').json()['items'] == []
    assert manager.get('/api/attendance?date=bad').status_code == 422


def test_demo_reset_clears_punches(world, monkeypatch):
    _, employee, _, clock = world
    punch(employee, clock, '2026-12-07 06:55', 'in')
    monkeypatch.setenv('SHIFTFLOW_DEMO_MODE', 'true')
    monkeypatch.setenv(demo.PASSWORD_ENV, 'x' * 16)
    demo.reset()
    with auth.database() as db:
        assert db.execute('SELECT count(*) FROM punches').fetchone()[0] == 0


def test_openapi_matches_models_and_responses(world):
    spec = json.loads(Path('contracts/openapi.json').read_text())
    schemas = spec['components']['schemas']
    actual = attendance.PunchWrite.model_json_schema()
    assert set(actual['properties']) == set(schemas['AttendancePunchWrite']['properties'])
    assert actual['required'] == schemas['AttendancePunchWrite']['required']
    manager, employee, _, clock = world
    record = punch(employee, clock, '2026-12-07 07:06', 'in').json()
    assert set(record) == set(schemas['AttendanceRecord']['properties']) == set(schemas['AttendanceRecord']['required'])
    me = employee.get('/api/attendance/me').json()
    assert set(me) == set(schemas['AttendanceMeResult']['properties'])
    assert set(me['next_shift']) == set(schemas['AttendanceShift']['properties'])
    daily = manager.get(f'/api/attendance?date={DAY}').json()
    assert set(daily) == set(schemas['AttendanceDailyResult']['properties'])
    assert all(set(r) == set(schemas['AttendanceDailyRecord']['properties']) for r in daily['items'])
    assert {s['properties']['status']['enum'][i] for s in [schemas['AttendanceRecord']] for i in range(9)} >= {record['status']}
