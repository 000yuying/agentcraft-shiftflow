"""SHIFT-S044：七休一與連續上班天數檢查（真實隔離 SQLite，不模擬資料庫）。"""
import json
from datetime import date, timedelta
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from app import auth, rest_rules
from app.main import app
from test_auth import signed

PATH = '/api/schedules/rest-check'
START = date(2026, 12, 21)


def day(i):
    return (START + timedelta(days=i)).isoformat()


def seed(plan, active=True):
    """plan: {員工編號: 有排班的日序列}；寫入工作區與已保存班表。"""
    workers = [{'code': c, 'name': f'測試員工{c[-1]}', 'max': 7, 'types': ['早班'], 'days': list(range(7))} for c in plan]
    data = {'start': START.isoformat(), 'workers': workers,
            'types': [{'name': '早班', 'time': '07:00–15:00', 'color': 'rose'}], 'demand': {}}
    assignments = [{'shift_id': f'{day(i)}_早班', 'date': day(i), 'worker_ids': [c for c, d in plan.items() if i in d]}
                   for i in range(7)]
    result = {'status': 'feasible', 'assignments': assignments, 'message': ''}
    with auth.database() as db:
        db.execute('INSERT OR REPLACE INTO workspace VALUES (1,?,?)', (json.dumps(data), json.dumps(result)))


def by_code(body):
    return {i['code']: i for i in body['items']}


def test_requires_login_and_viewer_can_read():
    assert TestClient(app).get(PATH).status_code == 401
    viewer = signed('viewer')
    assert viewer.get(PATH).status_code == 404  # 已登入但尚無工作區
    seed({'E-001': [0, 1]})
    response = viewer.get(PATH)
    assert response.status_code == 200
    assert 'no-store' in response.headers['cache-control']


def test_empty_states():
    client = signed()
    response = client.get(PATH)
    assert response.status_code == 404 and response.json() == {'error': '尚未建立工作區。'}
    with auth.database() as db:
        data = {'start': START.isoformat(), 'workers': [{'code': 'E-001', 'name': '甲', 'max': 1, 'types': [], 'days': []}],
                'types': [], 'demand': {}}
        db.execute('INSERT INTO workspace VALUES (1,?,NULL)', (json.dumps(data),))
    assert client.get(PATH).json() == {'error': '尚未產生可行班表。'}
    with auth.database() as db:
        db.execute('UPDATE workspace SET result=?', (json.dumps({'status': 'infeasible', 'assignments': []}),))
    assert client.get(PATH).status_code == 404


def test_levels_and_publish_gate():
    client = signed()
    seed({'E-001': range(7), 'E-002': range(6), 'E-003': [0, 1, 2, 4, 5], 'E-004': []})
    body = client.get(PATH).json()
    items = by_code(body)
    assert (items['E-001']['level'], items['E-001']['max_run']) == ('block', 7)
    assert (items['E-002']['level'], items['E-002']['max_run']) == ('warn', 6)
    assert (items['E-003']['level'], items['E-003']['max_run']) == ('ok', 3)
    assert (items['E-004']['level'], items['E-004']['work_days']) == ('ok', 0)
    assert body['status'] == 'block' and body['can_publish'] is False
    assert body['counts'] == {'ok': 2, 'warn': 1, 'block': 1}
    assert (body['warn_days'], body['block_days'], body['week_start']) == (6, 7, '2026-12-21')
    assert items['E-001']['runs'] == [{'start_date': day(0), 'end_date': day(6), 'length': 7, 'level': 'block',
                                       'open_start': True, 'open_end': True}]
    assert [d['run'] for d in items['E-001']['days']] == [1, 2, 3, 4, 5, 6, 7]
    assert [d['working'] for d in items['E-003']['days']] == [True, True, True, False, True, True, False]
    assert items['E-003']['runs'] == []


def test_warn_only_allows_publish_and_rest_day_resets_run():
    client = signed()
    seed({'E-001': [0, 1, 2, 3, 4, 5], 'E-002': [0, 1, 2, 4, 5, 6]})
    body = client.get(PATH).json()
    items = by_code(body)
    assert body['status'] == 'warn' and body['can_publish'] is True
    assert items['E-001']['runs'] == [{'start_date': day(0), 'end_date': day(5), 'length': 6, 'level': 'warn',
                                       'open_start': True, 'open_end': False}]
    # 中間休一天後各自只有 3 天，不累計。
    assert items['E-002']['level'] == 'ok' and items['E-002']['max_run'] == 3


def test_open_boundary_flags_only_when_touching_week_edge():
    client = signed()
    seed({'E-001': [1, 2, 3, 4, 5, 6]})
    run = by_code(client.get(PATH).json())['E-001']['runs'][0]
    assert (run['open_start'], run['open_end'], run['length']) == (False, True, 6)


def test_night_shift_counts_on_start_day():
    client = signed()
    # 班表 date 為開始日；週日（第 7 天）的跨日夜班算週日，不算下週一。
    seed({'E-001': range(7)})
    with auth.database() as db:
        row = db.execute('SELECT data, result FROM workspace').fetchone()
        data = json.loads(row['data'])
        data['types'] = [{'name': '晚班', 'time': '23:00–07:00', 'color': 'late'}]
        db.execute('UPDATE workspace SET data=?', (json.dumps(data),))
    body = client.get(PATH).json()
    assert [d['date'] for d in by_code(body)['E-001']['days']][-1] == day(6)
    assert by_code(body)['E-001']['max_run'] == 7


def test_inactive_worker_excluded_and_read_only():
    client = signed()
    seed({'E-001': range(7), 'E-002': range(7)})
    assert len(client.get(PATH).json()['items']) == 2
    person = client.get('/api/staff/E-001').json()
    person['active'] = False
    assert client.put('/api/staff/E-001', json=person).status_code == 200
    with auth.database() as db:  # 更新員工會使班表失效；還原保存結果以單獨驗證排除停用員工
        before = db.execute('SELECT data, result FROM workspace').fetchone()
        assert before['result'] is None
    seed({'E-001': range(7), 'E-002': range(7)})
    items = client.get(PATH).json()['items']
    assert [i['code'] for i in items] == ['E-002']
    with auth.database() as db:
        snapshot = tuple(db.execute('SELECT * FROM workspace').fetchone())
    client.get(PATH)
    with auth.database() as db:
        assert tuple(db.execute('SELECT * FROM workspace').fetchone()) == snapshot


def test_write_methods_not_allowed():
    client = signed()
    assert client.post(PATH, json={}).status_code == 405
    assert client.put(PATH, json={}).status_code == 405


def test_pure_run_calculation():
    worked = {START + timedelta(days=i) for i in (0, 1, 3, 4, 5)}
    days, runs = rest_rules.check_worker(START, worked)
    assert [d['run'] for d in days] == [1, 2, 0, 1, 2, 3, 0]
    assert [(r['length'], r['level']) for r in runs] == [(2, 'ok'), (3, 'ok')]  # 純函式列全部區間；API 只輸出 warn／block
    assert rest_rules.level_of(5) == 'ok' and rest_rules.level_of(6) == 'warn' and rest_rules.level_of(7) == 'block'


def check_shape(value, schema, spec):
    """以 OpenAPI 子集合（type、required、properties、items、enum、const 與 $ref）核對實際回應。"""
    if '$ref' in schema:
        schema = spec['components']['schemas'][schema['$ref'].split('/')[-1]]
    kind = schema.get('type')
    if kind == 'object':
        assert isinstance(value, dict)
        assert set(schema['required']) <= set(value), schema['required']
        assert set(value) <= set(schema['properties'])
        for key, item in value.items():
            check_shape(item, schema['properties'][key], spec)
    elif kind == 'array':
        assert isinstance(value, list)
        assert len(value) >= schema.get('minItems', 0) and len(value) <= schema.get('maxItems', 10**9)
        for item in value:
            check_shape(item, schema['items'], spec)
    elif kind == 'integer':
        assert type(value) is int and schema.get('minimum', value) <= value <= schema.get('maximum', value)
    elif kind == 'boolean':
        assert type(value) is bool
    elif kind == 'string':
        assert isinstance(value, str)
        if 'enum' in schema:
            assert value in schema['enum']
        if schema.get('format') == 'date':
            date.fromisoformat(value)


def test_response_matches_openapi():
    spec = json.loads(Path('contracts/openapi.json').read_text())
    operation = spec['paths'][PATH]['get']
    assert operation['security'] == [{'localSession': []}]
    assert set(operation['responses']) == {'200', '401', '404'}
    client = signed()
    seed({'E-001': range(7), 'E-002': range(6), 'E-003': [0]})
    check_shape(client.get(PATH).json(), operation['responses']['200']['content']['application/json']['schema'], spec)
    seed({'E-001': []})
    check_shape(client.get(PATH).json(), operation['responses']['200']['content']['application/json']['schema'], spec)
    error = signed('viewer')  # 另一個登入者；404 需符合 Error 結構
    with auth.database() as db:
        db.execute('DELETE FROM workspace')
    body = error.get(PATH).json()
    check_shape(body, operation['responses']['404']['content']['application/json']['schema'], spec)
