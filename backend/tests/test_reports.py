"""SHIFT-S032：工時彙總與薪資預估，以真實 SQLite、真實求解與 HTTP 中介層驗證。"""
import json
import subprocess
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from app import auth, demo, reports
from app.main import app
from test_auth import signed

HOURS, PAY = '/api/reports/hours', '/api/reports/pay-estimate'
CASES = ['07:00–15:00', '07:00-15:00', ' 07:00 – 15:00 ', '23:00–07:00', '09:00–09:10', '09:00–09:00',
         '24:00–08:00', '07:60–08:00', '7:00–15:00', '07:00~15:00', '07:00—15:00', '未提供時段', '早上', '']


def workspace():
    # 每個需求只有一人可排，求解結果固定：甲排週一早班與週二晚班，乙排週一彈性班。
    return {'start': '2026-12-07',
            'workers': [{'name': '甲', 'max': 5, 'types': ['早班', '晚班'], 'days': [0, 1]},
                        {'name': '乙', 'max': 5, 'types': ['彈性'], 'days': [0]}],
            'types': [{'name': '早班', 'time': '07:00–15:00', 'color': 'amber'},
                      {'name': '晚班', 'time': '23:00–07:00', 'color': 'late'},
                      {'name': '彈性', 'time': '依現場安排', 'color': 'rose'}],
            'demand': {'2026-12-07_早班': 1, '2026-12-08_晚班': 1, '2026-12-07_彈性': 1}}


@pytest.fixture
def manager():
    client = signed()
    assert client.put('/api/workspace', json={'workspace': workspace(), 'generate': True}).json()['result']['status'] == 'feasible'
    return client


def conforms(value, schema, spec):
    """不加依賴的簡易契約檢查：必要欄位、禁止多餘欄位與型別。"""
    if '$ref' in schema:
        schema = spec['components']['schemas'][schema['$ref'].rsplit('/', 1)[1]]
    kinds = schema.get('type')
    kinds = kinds if isinstance(kinds, list) else [kinds]
    python = {'object': dict, 'array': list, 'string': str, 'integer': int, 'boolean': bool, 'null': type(None)}
    assert any(isinstance(value, python[k]) and not (k == 'integer' and isinstance(value, bool)) for k in kinds), (value, kinds)
    if 'enum' in schema:
        assert value in schema['enum']
    if isinstance(value, dict) and 'properties' in schema:
        assert set(value) == set(schema['required']) == set(schema['properties'])
        for key, item in value.items():
            conforms(item, schema['properties'][key], spec)
    if isinstance(value, list):
        for item in value:
            conforms(item, schema['items'], spec)


def spec():
    return json.loads((Path(__file__).resolve().parents[1] / 'contracts/openapi.json').read_text())


@pytest.mark.parametrize('time', CASES)
def test_shift_minutes_matches_frontend(time):
    script = f"import {{ shiftHours }} from './schedule-model.js'; console.log(JSON.stringify(shiftHours({json.dumps(time)})));"
    output = subprocess.run(['node', '--input-type=module', '-e', script], cwd=Path(__file__).resolve().parents[2] / 'frontend',
                            capture_output=True, text=True, check=True).stdout
    expected = json.loads(output)
    actual = reports.shift_minutes(time)
    assert (None if actual is None else actual / 60) == expected


def test_shift_minutes_values():
    assert [reports.shift_minutes(t) for t in CASES] == [480, 480, 480, 480, 10, 0] + [None] * 8


def test_hours_report(manager):
    response = manager.get(HOURS)
    assert response.status_code == 200 and response.headers['cache-control'] == 'no-store'
    body = response.json()
    conforms(body, {'$ref': '#/components/schemas/HoursReport'}, spec())
    assert (body['week_start'], body['week_end'], body['schedule_status']) == ('2026-12-07', '2026-12-13', 'feasible')
    assert [t['minutes'] for t in body['shift_types']] == [480, 480, None]
    first, second = body['items']
    assert (first['code'], first['name'], first['shift_count'], first['scheduled_minutes'], first['unparsed_shift_count']) == ('E-001', '甲', 2, 960, 0)
    # 跨日晚班整段計入開始日。
    assert first['shifts'] == [{'date': '2026-12-07', 'shift': '早班', 'minutes': 480},
                               {'date': '2026-12-08', 'shift': '晚班', 'minutes': 480}]
    assert (second['shift_count'], second['scheduled_minutes'], second['unparsed_shift_count']) == (1, 0, 1)
    assert second['shifts'] == [{'date': '2026-12-07', 'shift': '彈性', 'minutes': None}]
    assert body['totals'] == {'worker_count': 2, 'shift_count': 3, 'scheduled_minutes': 960, 'unparsed_shift_count': 1}
    assert body['complete'] is False and '加班費與加班時數判定' in body['excluded']
    assert first['weekly_hours_limit'] is None and first['exceeds_weekly_hours_limit'] is None


@pytest.mark.parametrize('limit,expected', [(15, True), (16, False)])
def test_weekly_limit_comparison(manager, limit, expected):
    people = manager.get('/api/staff').json()['items']
    for person, value in zip(people, (limit, 0)):
        assert manager.put('/api/staff/' + person['code'], json={**person, 'weekly_hours_limit': value}).status_code == 200
    first, second = manager.get(HOURS).json()['items']
    assert first['exceeds_weekly_hours_limit'] is expected
    # 乙只有無法解析的班，0 分鐘不足以判斷是否超過上限。
    assert second['exceeds_weekly_hours_limit'] is None


def test_empty_and_unsolved_reports():
    client = signed()
    body = client.get(HOURS).json()
    conforms(body, {'$ref': '#/components/schemas/HoursReport'}, spec())
    assert body['week_start'] is None and body['items'] == [] and body['complete'] is True
    assert client.post(PAY, json={'hourly_rates': {}}).json()['total_base_pay'] == '0.00'
    assert client.put('/api/workspace', json={'workspace': workspace()}).status_code == 200
    body = client.get(HOURS).json()
    assert body['schedule_status'] is None and body['totals']['shift_count'] == 0 and body['complete'] is True
    data = workspace()
    data['workers'][0]['max'] = 0
    assert client.put('/api/workspace', json={'workspace': data, 'generate': True}).json()['result']['status'] == 'infeasible'
    body = client.get(HOURS).json()
    assert body['schedule_status'] == 'infeasible' and body['totals']['scheduled_minutes'] == 0


def test_pay_estimate(manager):
    response = manager.post(PAY, json={'hourly_rates': {'E-001': 183, 'E-002': 200}})
    assert response.status_code == 200
    body = response.json()
    conforms(body, {'$ref': '#/components/schemas/PayEstimateResult'}, spec())
    assert [(i['code'], i['hourly_rate'], i['base_pay']) for i in body['items']] == [('E-001', 183, '2928.00'), ('E-002', 200, None)]
    assert body['total_base_pay'] == '2928.00' and body['missing_rates'] == [] and body['complete'] is False
    partial = manager.post(PAY, json={'hourly_rates': {'E-001': 183}}).json()
    assert partial['missing_rates'] == ['E-002'] and partial['items'][1]['hourly_rate'] is None
    # 不保存時薪：再次查詢工時報表不含任何金額。
    assert 'hourly_rate' not in json.dumps(manager.get(HOURS).json())


def test_pay_rounding():
    client = signed()
    data = {'start': '2026-12-07', 'workers': [{'name': '短班', 'max': 1, 'types': ['短'], 'days': [0]}],
            'types': [{'name': '短', 'time': '09:00–09:07', 'color': 'mid'}], 'demand': {'2026-12-07_短': 1}}
    assert client.put('/api/workspace', json={'workspace': data, 'generate': True}).status_code == 200
    # 7 分鐘 × 200 ÷ 60 = 23.333…；7 × 205 ÷ 60 = 23.9166…
    assert client.post(PAY, json={'hourly_rates': {'E-001': 200}}).json()['items'][0]['base_pay'] == '23.33'
    body = client.post(PAY, json={'hourly_rates': {'E-001': 205}}).json()
    assert body['items'][0]['base_pay'] == '23.92' and body['total_base_pay'] == '23.92' and body['complete'] is True


@pytest.mark.parametrize('value', [{'hourly_rates': {'E-999': 200}}, {'hourly_rates': {'E-001': 0}},
                                   {'hourly_rates': {'E-001': 100001}}, {'hourly_rates': {'E-001': '200'}},
                                   {'hourly_rates': {'E-001': 200.5}}, {'hourly_rates': {'E-001': True}},
                                   {'hourly_rates': {'甲': 200}}, {'hourly_rates': None}, {}, [],
                                   {'hourly_rates': {}, 'overtime': 1.34}])
def test_pay_validation(manager, value):
    response = manager.post(PAY, json=value)
    assert response.status_code == 422 and set(response.json()) == {'error'}


def test_pay_body_limits(manager):
    assert manager.post(PAY, content=b'{' + b' ' * (128 * 1024) + b'}', headers={'Content-Type': 'application/json'}).status_code == 413
    assert manager.post(PAY, content=b'\xff', headers={'Content-Type': 'application/json'}).status_code == 422


def test_permissions(manager):
    anonymous = TestClient(app)
    assert anonymous.get(HOURS).status_code == 401
    assert anonymous.post(PAY, json={'hourly_rates': {}}).status_code == 401
    viewer = signed('viewer')
    assert viewer.get(HOURS).status_code == 403
    assert viewer.post(PAY, json={'hourly_rates': {}}).status_code == 403
    manager.headers['Origin'] = 'https://invalid.example'
    assert manager.post(PAY, json={'hourly_rates': {}}).status_code == 403
    del manager.headers['Origin']
    csrf = manager.headers.pop('X-CSRF-Token')
    assert manager.post(PAY, json={'hourly_rates': {}}).status_code == 403
    manager.headers['X-CSRF-Token'] = csrf
    assert manager.post(PAY, json={'hourly_rates': {}}).status_code == 200


def test_pay_rate_limited(manager):
    for _ in range(60 - len(app.state.write_limiter.hits.get('testclient', []))):
        assert manager.post(PAY, json={'hourly_rates': {}}).status_code == 200
    response = manager.post(PAY, json={'hourly_rates': {}})
    assert response.status_code == 429 and int(response.headers['Retry-After']) >= 1


def test_demo_reset_report_is_complete(monkeypatch):
    password = 'demo-password-for-tests'
    monkeypatch.setenv('SHIFTFLOW_DEMO_MODE', 'true')
    monkeypatch.setenv('SHIFTFLOW_DEMO_PASSWORD', password)
    demo.reset()
    client = TestClient(app)
    assert client.post('/api/auth/login', json={'username': 'manager@test.com', 'password': password}).status_code == 200
    body = client.get(HOURS).json()
    # 示範三種班別皆為 8 小時；12 人 × 每天 3 班 × 2 人 × 7 天 = 42 班次。
    assert body['complete'] is True and body['totals']['worker_count'] == len(demo.WORKERS)
    assert body['totals']['shift_count'] == 42 and body['totals']['scheduled_minutes'] == 42 * 480
