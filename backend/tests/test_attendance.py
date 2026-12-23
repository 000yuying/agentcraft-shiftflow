"""SHIFT-S022：員工打卡的真實 SQLite 寫入、班表比對、權限與契約。"""
import json
import sqlite3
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


def set_types(times):
    """直接改寫已保存工作區的班別時間文字（該欄位允許自由文字）。"""
    with auth.database() as db:
        data = json.loads(db.execute('SELECT data FROM workspace WHERE id=1').fetchone()[0])
        for item in data['types']:
            item['time'] = times.get(item['name'], item['time'])
        db.execute('UPDATE workspace SET data=? WHERE id=1', (json.dumps(data, ensure_ascii=False),))


@pytest.mark.parametrize('text', ['99:00–15:00', '07:60–15:00', '07:00–24:00', '07:00–15:99', '依現場公告'])
def test_unreadable_shift_time_is_skipped_without_breaking_others(world, text):
    manager, employee, _, clock = world
    set_types({'早班': text})
    rows = manager.get(f'/api/attendance?date={DAY}')
    assert rows.status_code == 200 and [r['shift']['type'] for r in rows.json()['items']] == ['晚班']
    me = employee.get('/api/attendance/me')
    assert me.status_code == 200 and me.json()['next_shift']['type'] == '晚班'
    # 對應不到可比對的班別仍可打卡；同一天時間正確的晚班照常比對。
    first = punch(employee, clock, '2026-12-07 07:06', 'in')
    assert first.status_code == 201 and first.json()['status'] == 'unscheduled'
    assert punch(employee, clock, '2026-12-07 15:00', 'out').status_code == 201
    late = punch(employee, clock, '2026-12-07 23:06', 'in')
    assert late.status_code == 201 and late.json()['shift']['type'] == '晚班' and late.json()['late_minutes'] == 6


def keyed(client, clock, when, key, kind, **extra):
    clock['now'] = at(when)
    return client.post('/api/attendance/punch', json={'kind': kind, **extra}, headers={'Idempotency-Key': key})


def count():
    with auth.database() as db:
        return db.execute('SELECT count(*) FROM punches').fetchone()[0]


def test_resent_out_punch_does_not_close_the_next_record(world):
    _, employee, _, clock = world
    assert keyed(employee, clock, '2026-12-07 07:00', 'in-0000001', 'in').status_code == 201
    done = keyed(employee, clock, '2026-12-07 12:00', 'out-0000001', 'out')
    assert done.status_code == 201
    again = keyed(employee, clock, '2026-12-07 13:00', 'in-0000002', 'in').json()
    # 第一次下班的回應遺失，員工再次上班後裝置才重送。
    replay = keyed(employee, clock, '2026-12-07 13:05', 'out-0000001', 'out')
    assert replay.status_code == 201 and replay.json() == done.json()
    assert count() == 3
    state = employee.get('/api/attendance/me').json()
    assert state['state'] == 'working'
    assert next(i for i in state['items'] if i['id'] == again['id'])['out_at'] is None


def test_resent_in_punch_returns_same_record_even_after_out(world):
    _, employee, _, clock = world
    first = keyed(employee, clock, '2026-12-07 07:06', 'in-0000001', 'in')
    replay = keyed(employee, clock, '2026-12-07 07:08', 'in-0000001', 'in')
    assert replay.status_code == 201 and replay.json() == first.json() and count() == 1
    done = keyed(employee, clock, '2026-12-07 15:00', 'out-0000001', 'out').json()
    # 已下班後重送上班：不新增上班，回傳同一筆的目前內容。
    assert keyed(employee, clock, '2026-12-07 15:10', 'in-0000001', 'in').json() == done
    assert count() == 2 and employee.get('/api/attendance/me').json()['state'] == 'idle'


def test_resend_after_offline_window_still_returns_record(world):
    _, employee, _, clock = world
    sent = {'client_time': '2026-12-07T07:00:00+08:00'}
    first = keyed(employee, clock, '2026-12-07 07:10', 'in-0000001', 'in', **sent).json()
    late = keyed(employee, clock, '2026-12-08 12:00', 'in-0000001', 'in', client_time='2026-12-06T23:00:00Z')
    assert late.status_code == 201 and late.json()['id'] == first['id'] and count() == 1


def test_same_key_with_different_content_conflicts(world):
    _, employee, _, clock = world
    sent = {'client_time': '2026-12-07T07:00:00+08:00'}
    assert keyed(employee, clock, '2026-12-07 07:10', 'in-0000001', 'in', **sent).status_code == 201
    for kind, extra in (('out', sent), ('in', {}), ('in', {'client_time': '2026-12-07T07:01:00+08:00'})):
        response = keyed(employee, clock, '2026-12-07 07:11', 'in-0000001', kind, **extra)
        assert response.status_code == 409 and '識別碼' in response.json()['error']
    assert count() == 1


def test_rejected_punch_does_not_consume_key(world):
    _, employee, _, clock = world
    assert keyed(employee, clock, '2026-12-07 07:00', 'shared-0001', 'out').status_code == 409
    assert keyed(employee, clock, '2026-12-07 07:01', 'shared-0001', 'in').status_code == 201


@pytest.mark.parametrize('key', ['', 'short', 'x' * 129, 'has space 1', 'semi;colon1'])
def test_invalid_key_writes_nothing(world, key):
    _, employee, _, clock = world
    response = keyed(employee, clock, '2026-12-07 07:00', key, 'in')
    assert response.status_code == 422 and '識別碼' in response.json()['error'] and count() == 0


def test_key_is_scoped_to_the_employee(world):
    manager, employee, code, clock = world
    other = manager.post('/api/staff', json={**manager.get('/api/staff/' + code).json(), 'code': None, 'name': '另一位員工',
                                           'account_username': None, 'account_status': 'unlinked'}).json()
    value = attendance.PunchWrite(kind='in')
    mine = keyed(employee, clock, '2026-12-07 07:00', 'in-0000001', 'in').json()
    with auth.database() as db:
        db.execute('BEGIN IMMEDIATE')
        theirs = attendance.punch(db, other['code'], value, 'in-0000001')
    assert theirs != mine['id'] and count() == 2


def test_database_rejects_duplicate_key(world):
    with auth.database() as db:
        row = "INSERT INTO punch_requests(code,request_key,kind,punch_id) VALUES ('E-001','in-0000001','in',?)"
        db.execute(row, (1,))
        with pytest.raises(sqlite3.IntegrityError):
            db.execute(row, (2,))


def test_old_database_upgrades_and_keeps_punches(world):
    _, employee, code, clock = world
    punch(employee, clock, '2026-12-07 07:00', 'in')
    with auth.database() as db:  # 回到沒有識別碼資料表的舊版，並保留既有打卡
        db.execute('DROP TABLE punch_requests')
        before = [tuple(r) for r in db.execute('SELECT * FROM punches')]
    assert keyed(employee, clock, '2026-12-07 15:00', 'out-0000001', 'out').status_code == 201
    with auth.database() as db:
        assert [tuple(r) for r in db.execute('SELECT * FROM punches ORDER BY id')][:1] == before
    assert keyed(employee, clock, '2026-12-07 15:01', 'out-0000001', 'out').status_code == 201 and count() == 2


def test_demo_reset_clears_request_keys(world, monkeypatch):
    _, employee, _, clock = world
    keyed(employee, clock, '2026-12-07 07:00', 'in-0000001', 'in')
    monkeypatch.setenv('SHIFTFLOW_DEMO_MODE', 'true')
    monkeypatch.setenv(demo.PASSWORD_ENV, 'x' * 16)
    demo.reset()
    with auth.database() as db:
        assert db.execute('SELECT count(*) FROM punch_requests').fetchone()[0] == 0


def test_openapi_declares_optional_key():
    spec = json.loads(Path('contracts/openapi.json').read_text())
    header = next(p for p in spec['paths']['/api/attendance/punch']['post']['parameters'] if p['name'] == 'Idempotency-Key')
    assert header['in'] == 'header' and header['required'] is False
    assert header['schema'] == {'type': 'string', 'pattern': attendance.REQUEST_KEY.pattern}
