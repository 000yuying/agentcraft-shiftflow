"""SHIFT-S046：兩班間隔不足 11 小時警示（真實隔離 SQLite，不模擬資料庫）。"""
import json
from datetime import date, timedelta
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from app import auth, rest_interval
from app.main import app
from test_auth import signed

PATH = '/api/schedules/rest-interval-check'
START = date(2026, 12, 21)
TYPES = {'早班': '07:00–15:00', '中班': '15:00–23:00', '晚班': '23:00–07:00'}


def shift(day, time, week='current', name='班'):
    return {'date': day, 'type': name, 'time': time, 'week': week}


def rests(shifts):
    return [(v['rest_minutes'], v['shortfall_minutes']) for v in rest_interval.check_worker(shifts)[0]]


def seed(plan, start=START, types=TYPES, demand_types=None):
    """plan: {員工編號: [(週內第幾天, 班別)]}；寫入工作區與可行班表。"""
    day = lambda i: (start + timedelta(days=i)).isoformat()
    workers = [{'code': c, 'name': f'測試員工{c[-1]}', 'max': 14, 'types': list(types), 'days': list(range(7))}
               for c in plan]
    cells = {}
    for code, shifts in plan.items():
        for i, name in shifts:
            cells.setdefault((i, name), []).append(code)
    data = {'start': start.isoformat(), 'workers': workers,
            'types': [{'name': n, 'time': t, 'color': 'rose'} for n, t in types.items()],
            'demand': {f'{day(i)}_{n}': len(c) for (i, n), c in cells.items()}}
    assignments = [{'shift_id': f'{day(i)}_{n}', 'date': day(i), 'worker_ids': cells.get((i, n), [])}
                   for i in range(7) for n in types]
    result = {'status': 'feasible', 'assignments': assignments, 'message': ''}
    with auth.database() as db:
        db.execute('INSERT OR REPLACE INTO workspace VALUES (1,?,?)', (json.dumps(data), json.dumps(result)))


def publish(client, week):
    draft = client.get(f'/api/publications/{week}/draft?source=workspace')
    assert draft.status_code == 200, draft.text
    body = draft.json()
    response = client.post(f'/api/publications/{week}', json={
        'source': 'workspace', 'revision': body['revision'], 'expected_version': body['latest_version'],
        'confirm_token': body['check']['confirm_token']})
    assert response.status_code == 200, response.text


def by_code(body):
    return {i['code']: i for i in body['items']}


@pytest.mark.parametrize('next_time,expected', [
    ('10:00–12:00', []),                # 剛好 11 小時
    ('10:01–12:00', []),
    ('09:59–12:00', [(659, 1)]),        # 少 1 分鐘
    ('07:00–12:00', [(480, 180)]),
])
def test_eleven_hour_boundary(next_time, expected):
    assert rests([shift('2026-12-21', '15:00–23:00'), shift('2026-12-22', next_time)]) == expected


def test_overnight_shift_ends_next_day():
    violations, _, _ = rest_interval.check_worker(
        [shift('2026-12-22', '23:00–07:00', name='晚班'), shift('2026-12-23', '15:00-23:00', name='中班')])
    assert violations == [{
        'previous': {'date': '2026-12-22', 'type': '晚班', 'time': '23:00–07:00', 'week': 'current',
                     'start': '2026-12-22T23:00', 'end': '2026-12-23T07:00'},
        'next': {'date': '2026-12-23', 'type': '中班', 'time': '15:00-23:00', 'week': 'current',
                 'start': '2026-12-23T15:00', 'end': '2026-12-23T23:00'},
        'rest_minutes': 480, 'shortfall_minutes': 180, 'overlap': False}]


@pytest.mark.parametrize('first,second', [('2026-11-30', '2026-12-01'), ('2026-12-31', '2027-01-01'),
                                          ('2028-02-28', '2028-02-29')])
def test_across_month_year_and_leap_day(first, second):
    assert rests([shift(first, '23:00–07:00'), shift(second, '08:00–12:00')]) == [(60, 600)]


def test_multiple_shifts_same_day_in_any_order():
    day = '2026-12-21'
    assert rests([shift(day, '17:00–21:00'), shift(day, '07:00–11:00')]) == [(360, 300)]


def test_overlap_and_long_shift_covering_short_one():
    day = '2026-12-21'
    violations, _, _ = rest_interval.check_worker(
        [shift(day, '00:00–20:00', name='長'), shift(day, '01:00–02:00', name='短'), shift(day, '22:00–23:00', name='後')])
    assert [(v['previous']['type'], v['next']['type'], v['rest_minutes'], v['overlap']) for v in violations] == [
        ('長', '短', 0, True), ('長', '後', 120, False)]
    assert violations[0]['shortfall_minutes'] == 660


@pytest.mark.parametrize('time,reason', [
    ('全天', rest_interval.BAD_FORMAT), ('7:00–15:00', rest_interval.BAD_FORMAT),
    ('07:00–24:00', rest_interval.BAD_FORMAT), ('07:60–15:00', rest_interval.BAD_FORMAT),
    ('07:00~15:00', rest_interval.BAD_FORMAT), ('07:00–15:00（休 1h）', rest_interval.BAD_FORMAT),
    ('07:00–07:00', rest_interval.SAME_TIME), (None, rest_interval.NOT_DEFINED),
])
def test_unparseable_time_is_reported(time, reason):
    violations, unchecked, _ = rest_interval.check_worker([shift('2026-12-21', time)])
    assert violations == [] and [u['reason'] for u in unchecked] == [reason]


def test_login_and_manager_only():
    assert TestClient(app).get(PATH).status_code == 401
    seed({'E-001': [(0, '早班')]})
    response = signed('viewer').get(PATH)
    assert response.status_code == 403 and response.json() == {'error': '需要排班管理者權限。'}
    response = signed().get(PATH)
    assert response.status_code == 200 and 'no-store' in response.headers['cache-control']


def test_empty_states_and_read_methods_only():
    client = signed()
    assert client.get(PATH).json() == {'error': '尚未建立工作區。'}
    seed({'E-001': [(0, '早班')]})
    with auth.database() as db:
        db.execute('UPDATE workspace SET result=NULL')
    response = client.get(PATH)
    assert response.status_code == 404 and response.json() == {'error': '尚未產生可行班表。'}
    assert client.post(PATH, json={}).status_code == 405


def test_warns_without_blocking_and_marks_unchecked_ranges():
    client = signed()
    seed({'E-001': [(1, '晚班'), (2, '中班')], 'E-002': [(0, '早班'), (1, '早班')]})
    body = client.get(PATH).json()
    items = by_code(body)
    assert (body['status'], body['can_publish'], body['required_minutes']) == ('warn', True, 660)
    assert body['counts'] == {'ok': 1, 'incomplete': 0, 'warn': 1}
    assert items['E-001']['violations'][0]['shortfall_minutes'] == 180 and items['E-001']['name'] == '測試員工1'
    assert items['E-002']['level'] == 'ok'
    assert (items['E-001']['min_rest_minutes'], items['E-002']['min_rest_minutes']) == (480, 960)
    assert body['previous_week'] == {'week_start': '2026-12-14', 'version': None, 'status': 'not_checked'}
    assert [r['boundary'] for r in body['unchecked_ranges']] == ['previous', 'next']
    publish(client, START.isoformat())  # 有警示仍可發布


def test_unparseable_type_never_passes_silently():
    client = signed()
    seed({'E-001': [(0, '支援')], 'E-002': [(0, '早班')]}, types={**TYPES, '支援': '彈性'})
    body = client.get(PATH).json()
    item = by_code(body)['E-001']
    assert (body['status'], item['level'], item['violations']) == ('incomplete', 'incomplete', [])
    assert item['min_rest_minutes'] is None
    assert item['unchecked_shifts'] == [{'date': START.isoformat(), 'type': '支援', 'time': '彈性',
                                        'week': 'current', 'reason': rest_interval.BAD_FORMAT}]
    assert body['counts'] == {'ok': 1, 'incomplete': 1, 'warn': 0}


def test_previous_published_week_across_year():
    client = signed()
    week = date(2027, 1, 4)
    seed({'E-001': [(6, '晚班')], 'E-002': [(6, '中班')]}, start=week - timedelta(days=7))
    publish(client, '2026-12-28')
    seed({'E-001': [(0, '中班')], 'E-002': [(0, '中班')]}, start=week)
    body = client.get(PATH).json()
    items = by_code(body)
    violation = items['E-001']['violations'][0]
    assert (violation['previous']['week'], violation['previous']['end'], violation['rest_minutes']) == (
        'previous', '2027-01-04T07:00', 480)
    assert items['E-002']['violations'] == []
    assert body['previous_week'] == {'week_start': '2026-12-28', 'version': 1, 'status': 'checked'}
    assert [r['boundary'] for r in body['unchecked_ranges']] == ['next']


def test_previous_week_long_shift_starting_two_days_before():
    client = signed()
    before = START - timedelta(days=7)
    seed({'E-001': [(5, '長班')]}, start=before, types={'長班': '23:00–22:00'})
    publish(client, before.isoformat())
    seed({'E-001': [(0, '早班')]})
    violation = by_code(client.get(PATH).json())['E-001']['violations'][0]
    assert (violation['previous']['date'], violation['rest_minutes']) == ('2026-12-19', 540)


def test_previous_week_uses_latest_version_and_skips_internal_pairs():
    client = signed()
    before = START - timedelta(days=7)
    seed({'E-001': [(6, '晚班')]}, start=before)
    publish(client, before.isoformat())
    # 第二版改掉週日晚班；週六晚班接週日中班屬上一週內部，不列入本週。
    seed({'E-001': [(5, '晚班'), (6, '中班')]}, start=before)
    publish(client, before.isoformat())
    seed({'E-001': [(0, '中班')]})
    body = client.get(PATH).json()
    assert body['previous_week']['version'] == 2 and body['status'] == 'ok'
    assert by_code(body)['E-001']['violations'] == []


def test_previous_week_with_unparseable_time_is_partial():
    client = signed()
    before = START - timedelta(days=7)
    seed({'E-001': [(0, '支援'), (6, '支援')]}, start=before, types={**TYPES, '支援': '彈性'})
    publish(client, before.isoformat())
    seed({'E-001': [(0, '中班')]})
    body = client.get(PATH).json()
    assert body['status'] == 'incomplete' and body['previous_week']['status'] == 'partial'
    # 只回報會影響交界的班次，上週一的班次不列入。
    assert [(u['date'], u['week']) for u in by_code(body)['E-001']['unchecked_shifts']] == [('2026-12-20', 'previous')]


def test_previous_week_published_from_saved_source_has_no_times():
    client = signed()
    seed({'E-001': []}, start=START - timedelta(days=7))
    client.get(PATH)  # 建立員工資料
    day = (START - timedelta(days=1)).isoformat()
    payload = {'shifts': [{'id': '週日夜', 'date': day, 'demand': 1}],
               'workers': [{'id': 'E-001', 'max_shifts': 1, 'available': ['週日夜']}]}
    assert client.post('/api/schedules/save?identity=code', json=payload).status_code == 200
    week = (START - timedelta(days=7)).isoformat()
    draft = client.get(f'/api/publications/{week}/draft?source=saved').json()
    assert client.post(f'/api/publications/{week}', json={
        'source': 'saved', 'revision': draft['revision'], 'expected_version': 0,
        'confirm_token': draft['check']['confirm_token']}).status_code == 200
    seed({'E-001': [(0, '早班')]})
    body = client.get(PATH).json()
    assert body['status'] == 'incomplete' and body['previous_week']['status'] == 'partial'
    assert by_code(body)['E-001']['unchecked_shifts'] == [
        {'date': day, 'type': '週日夜', 'time': None, 'week': 'previous', 'reason': rest_interval.NOT_DEFINED}]


def test_inactive_worker_excluded_and_read_only():
    client = signed()
    seed({'E-001': [(0, '早班')], 'E-002': [(0, '早班')]})
    client.get(PATH)
    with auth.database() as db:
        db.execute("UPDATE staff SET data=json_set(data,'$.active',json('false')) WHERE code='E-001'")
        before = tuple(db.execute('SELECT * FROM workspace').fetchone())
    assert [i['code'] for i in client.get(PATH).json()['items']] == ['E-002']
    with auth.database() as db:
        assert tuple(db.execute('SELECT * FROM workspace').fetchone()) == before


def check_shape(value, schema, spec):
    """以本端點用到的 OpenAPI 子集合核對實際回應。"""
    if '$ref' in schema:
        schema = spec['components']['schemas'][schema['$ref'].split('/')[-1]]
    kinds = schema['type'] if isinstance(schema['type'], list) else [schema['type']]
    if value is None:
        assert 'null' in kinds
        return
    kind = kinds[0]
    if kind == 'object':
        assert isinstance(value, dict)
        assert set(schema['required']) <= set(value), schema['required']
        assert set(value) <= set(schema['properties'])
        for key, item in value.items():
            check_shape(item, schema['properties'][key], spec)
    elif kind == 'array':
        assert isinstance(value, list)
        for item in value:
            check_shape(item, schema['items'], spec)
    elif kind == 'integer':
        assert type(value) is int and schema.get('minimum', value) <= value <= schema.get('maximum', value)
    elif kind == 'boolean':
        assert type(value) is bool and schema.get('const', value) == value
    else:
        assert kind == 'string' and isinstance(value, str) and value in schema.get('enum', [value])
        if schema.get('format') == 'date':
            date.fromisoformat(value)


def test_response_matches_openapi():
    spec = json.loads(Path('contracts/openapi.json').read_text())
    operation = spec['paths'][PATH]['get']
    assert operation['security'] == [{'localSession': []}]
    assert set(operation['responses']) == {'200', '401', '403', '404'}
    client = signed()
    schema = lambda code: operation['responses'][code]['content']['application/json']['schema']
    check_shape(client.get(PATH).json(), schema('404'), spec)
    check_shape(signed('viewer').get(PATH).json(), schema('403'), spec)
    check_shape(TestClient(app).get(PATH).json(), schema('401'), spec)
    before = START - timedelta(days=7)
    types = {**TYPES, '支援': '彈性'}
    seed({'E-001': [(6, '晚班')]}, start=before, types=types)
    check_shape(client.get(PATH).json(), schema('200'), spec)
    publish(client, before.isoformat())
    seed({'E-001': [(0, '中班'), (1, '支援')]}, types=types)
    body = client.get(PATH).json()
    assert body['items'][0]['violations'] and body['items'][0]['unchecked_shifts']
    check_shape(body, schema('200'), spec)
