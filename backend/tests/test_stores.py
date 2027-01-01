"""SHIFT-S034：真實 SQLite 的多店總覽、授權隔離與資料相容。"""
import json
from datetime import date
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from app import auth, demo, store_cli, stores
from app.main import app
from test_auth import signed, PASSWORD
from test_staff import seed

URL = '/api/stores/overview'
WEEK = '?week_start=2026-12-07'


@pytest.fixture
def world():
    """兩家店：管理者主店為甲店；乙店另有一名兼職。"""
    manager = signed()
    person = seed(manager)
    person.update(account_username='manager', account_status='active', home_store='甲店',
                  available_stores=['甲店', '乙店'], role='店長')
    assert manager.put('/api/staff/' + person['code'], json=person).status_code == 200
    other = manager.post('/api/staff', json={**person, 'code': None, 'name': '乙店兼職', 'account_username': None,
        'account_status': 'unlinked', 'home_store': '乙店', 'available_stores': ['乙店'],
        'role': '兼職', 'employment_type': '兼職'})
    assert other.status_code == 201, other.text
    return manager, person, other.json()


def command(*args):
    assert store_cli.main(list(args)) == 0


def by_name(client, query=WEEK):
    response = client.get(URL + query)
    assert response.status_code == 200, response.text
    return {s['name']: s for s in response.json()['stores']}


def ids():
    with auth.database() as db:
        return {r['name']: stores.store_code(r['id']) for r in db.execute('SELECT * FROM stores')}


def test_manager_sees_only_own_store_and_cannot_guess_ids(world):
    manager, _, other = world
    value = manager.get(URL + WEEK).json()
    assert value['scope'] == 'own' and [s['name'] for s in value['stores']] == ['甲店']
    assert value['summary']['store_count'] == 1 and value['summary']['staff_count'] == 1
    assert other['name'] not in json.dumps(value, ensure_ascii=False)
    mine, theirs = ids()['甲店'], ids()['乙店']
    assert manager.get(f'/api/stores/{mine}/overview{WEEK}').json()['store']['name'] == '甲店'
    denied = [manager.get(f'/api/stores/{i}/overview{WEEK}') for i in (theirs, 'ST-999', 'bad', '1')]
    assert {r.status_code for r in denied} == {404}
    assert len({r.text for r in denied}) == 1


def test_hq_grant_and_revoke(world):
    manager, _, _ = world
    command('grant-hq', 'manager')
    value = manager.get(URL + WEEK).json()
    assert value['scope'] == 'all' and value['summary']['staff_count'] == 2
    assert value['summary']['cross_store_staff_count'] == 1
    assert manager.get(f"/api/stores/{ids()['乙店']}/overview{WEEK}").status_code == 200
    assert manager.get('/api/auth/me').json()['role'] == 'manager'
    command('revoke-hq', 'manager')
    assert list(by_name(manager)) == ['甲店']
    assert store_cli.main(['revoke-hq', 'manager']) == 1
    assert store_cli.main(['grant-hq', 'nobody']) == 1


def test_viewer_anonymous_and_unlinked_are_denied(world):
    manager, person, _ = world
    anonymous = TestClient(app)
    for url in (URL, '/api/stores/ST-001/overview'):
        assert anonymous.get(url).status_code == 401
    viewer = signed('viewer')
    assert viewer.get(URL).status_code == 403
    assert viewer.get('/api/stores/ST-001/overview').status_code == 403
    command('grant-hq', 'viewer')
    assert viewer.get(URL).json()['scope'] == 'all'
    # 授權者的員工資料停用後不得繼續查看。
    person.update(account_username='viewer')
    manager.put('/api/staff/' + person['code'], json={**person, 'active': False})
    assert viewer.get(URL).status_code == 403
    assert manager.get(URL).status_code == 403
    assert manager.get(URL).headers['cache-control'] == 'no-store'


def test_schedule_metrics_only_for_designated_store(world):
    manager, person, _ = world
    command('grant-hq', 'manager')
    before = by_name(manager)
    assert all(s['schedule'] is None for s in before.values())
    assert manager.get(URL + WEEK).json()['summary']['unpublished_count'] is None
    assert before['甲店']['managers'] == [{'code': person['code'], 'name': person['name']}]
    assert before['甲店']['support_available_count'] == 0 and before['乙店']['support_available_count'] == 1
    command('schedule-store', '甲店')
    value = by_name(manager)
    schedule = value['甲店']['schedule']
    assert value['乙店']['schedule'] is None
    assert schedule['status'] == 'draft' and len(schedule['days']) == 7
    assert by_name(manager, '?week_start=2026-12-14')['甲店']['schedule']['status'] == 'not_created'
    # 需求超過可排人力：無可行班表時不捏造實排與缺班。
    data = manager.get('/api/workspace?identity=code').json()['workspace']
    data['demand'] = {'2026-12-08_' + data['types'][0]['name']: 5}
    assert manager.put('/api/workspace?identity=code', json={'workspace': data, 'generate': True}).status_code == 200
    short = by_name(manager)['甲店']['schedule']
    assert short['generated'] is False and short['required'] == 5
    assert short['assigned'] is None and short['shortage'] is None and short['coverage_percent'] is None
    assert short['days'][1]['required'] == 5 and short['days'][1]['available'] < 5
    data['demand'] = {'2026-12-08_' + data['types'][0]['name']: 1}
    manager.put('/api/workspace?identity=code', json={'workspace': data, 'generate': True})
    ready = by_name(manager)['甲店']['schedule']
    assert (ready['assigned'], ready['shortage'], ready['coverage_percent']) == (1, 0, 100.0)
    base = '/api/publications/2026-12-07'
    draft = manager.get(base + '/draft?source=workspace').json()
    body = {'source': 'workspace', 'revision': draft['revision'], 'expected_version': 0,
            'confirm_token': draft['check']['confirm_token']}
    assert manager.post(base, json=body).status_code == 200
    published = by_name(manager)['甲店']['schedule']
    assert published['status'] == 'published' and published['version'] == 1
    assert published['published_at'].endswith('+08:00')
    assert published['recipient_count'] >= 1 and published['read_count'] == 0
    assert manager.get(URL + WEEK).json()['summary']['unpublished_count'] == 0
    command('schedule-store', '--clear')
    assert by_name(manager)['甲店']['schedule'] is None
    assert store_cli.main(['schedule-store', '不存在']) == 1


def test_zero_max_shifts_is_not_available(world):
    """每週最多班數為 0 的員工，求解器不會排入，草稿與發布版都不算可排人力。"""
    manager, person, other = world
    command('grant-hq', 'manager')
    command('schedule-store', '甲店')
    data = manager.get('/api/workspace?identity=code').json()['workspace']
    shift = '2026-12-08_' + data['types'][0]['name']

    def save(limits, demand=1):
        data['demand'] = {shift: demand}
        for worker in data['workers']:
            worker['max'] = limits[worker['code']]
        assert manager.put('/api/workspace?identity=code', json={'workspace': data, 'generate': True}).status_code == 200
        return by_name(manager)['甲店']['schedule']

    mine, theirs = person['code'], other['code']
    assert save({mine: 1, theirs: 1})['days'][1]['available'] == 2
    none = save({mine: 0, theirs: 0})
    assert none['generated'] is False and none['days'][1]['available'] == 0
    # 可排人數 1、需求 2：與求解器的無解結果一致。
    short = save({mine: 0, theirs: 1}, demand=2)
    assert short['generated'] is False and short['days'][1]['available'] == 1
    ready = save({mine: 0, theirs: 1})
    assert ready['generated'] is True and ready['days'][1]['available'] == 1
    base = '/api/publications/2026-12-07'
    draft = manager.get(base + '/draft?source=workspace').json()
    body = {'source': 'workspace', 'revision': draft['revision'], 'expected_version': 0,
            'confirm_token': draft['check']['confirm_token']}
    assert manager.post(base, json=body).status_code == 200
    published = by_name(manager)['甲店']['schedule']
    assert published['status'] == 'published' and published['days'][1]['available'] == 1


def test_availability_missing_requires_window(world):
    manager, _, other = world
    command('grant-hq', 'manager')
    assert by_name(manager)['乙店']['availability_missing_count'] is None
    with auth.database() as db:
        db.execute("INSERT INTO availability_windows VALUES ('2026-12-07','2026-12-04T18:00:00+08:00')")
    assert by_name(manager)['乙店']['availability_missing_count'] == 1
    with auth.database() as db:
        db.execute("INSERT INTO availabilities VALUES ('2026-12-07',?,'[]')", (other['code'],))
    assert by_name(manager)['乙店']['availability_missing_count'] == 0


def test_store_ids_stable_and_existing_data_untouched(world):
    manager, _, _ = world
    command('grant-hq', 'manager')
    with auth.database() as db:
        before = [tuple(r) for r in db.execute('SELECT * FROM staff')]
    by_name(manager)
    first = ids()
    by_name(manager)
    assert ids() == first
    with auth.database() as db:
        assert [tuple(r) for r in db.execute('SELECT * FROM staff')] == before


def test_query_count_does_not_grow_with_stores(world):
    manager, person, _ = world
    command('grant-hq', 'manager')
    command('schedule-store', '甲店')

    def count():
        statements = []
        with auth.database() as db:
            stores.sync(db)
            db.set_trace_callback(statements.append)
            stores.overview(db, {'username': 'manager', 'role': 'manager'}, date(2026, 12, 7))
        return len(statements)

    def body(name, store):
        return {**person, 'code': None, 'name': name, 'account_username': None, 'account_status': 'unlinked',
                'home_store': store, 'available_stores': [store]}

    added = [manager.post('/api/staff', json=body(f'員工{i}', '甲店')).json() for i in range(5)]
    count()
    before = count()
    # 員工人數不變、只增加門市數，查詢次數應相同。
    for i, one in enumerate(added):
        value = {**body(one['name'], f'分店{i}'), 'code': one['code']}
        assert manager.put('/api/staff/' + one['code'], json=value).status_code == 200
    count()
    assert len(ids()) == 7
    assert count() == before


def test_week_input_and_taiwan_default(world):
    manager, _, _ = world
    for week in ('bad', '2026-13-01', '20261207', '9999-12-31', ''):
        assert manager.get(URL + '?week_start=' + week).status_code == 422, week
    assert stores.next_week(date(2026, 12, 20)) == date(2026, 12, 21)
    assert stores.next_week(date(2026, 12, 21)) == date(2026, 12, 28)
    value = manager.get(URL).json()
    assert value['week_start'] == stores.next_week().isoformat()
    assert value['generated_at'].endswith('+08:00')


def test_response_fields_match_contract(world):
    manager, _, _ = world
    command('schedule-store', '甲店')
    schemas = json.loads(Path('contracts/openapi.json').read_text())['components']['schemas']

    def check(value, name):
        assert set(value) == set(schemas[name]['properties']) == set(schemas[name]['required']), name

    overview = manager.get(URL + WEEK).json()
    check(overview, 'StoreOverviewList')
    check(overview['summary'], 'StoreSummary')
    store = overview['stores'][0]
    check(store, 'StoreOverview')
    check(store['managers'][0], 'StoreManagerRef')
    check(store['schedule'], 'StoreSchedule')
    check(store['schedule']['days'][0], 'StoreScheduleDay')
    check(manager.get(f"/api/stores/{store['id']}/overview{WEEK}").json(), 'StoreOverviewDetail')


def test_demo_reset_clears_hq_access(world, monkeypatch):
    command('grant-hq', 'manager')
    command('schedule-store', '甲店')
    monkeypatch.setenv('SHIFTFLOW_DEMO_MODE', 'true')
    monkeypatch.setenv('SHIFTFLOW_DEMO_PASSWORD', PASSWORD)
    demo.reset()
    with auth.database() as db:
        assert db.execute('SELECT count(*) FROM hq_access').fetchone()[0] == 0
        assert db.execute('SELECT count(*) FROM stores').fetchone()[0] == 0
