"""SHIFT-S062：工時表 CSV 匯出；數字逐欄比對報表 API。"""
import csv
import io
import json
from decimal import Decimal
from urllib.parse import unquote
import pytest
from fastapi.testclient import TestClient
from app import auth, reports_export
from app.main import app
from test_auth import signed
from test_reports import HOURS, PAY, manager, spec, workspace  # noqa: F401（manager 為 fixture）

EXPORT, PAY_EXPORT = HOURS + '/export', PAY + '/export'


def table(response):
    assert response.status_code == 200, response.text
    assert response.content.startswith(b'\xef\xbb\xbf') and response.content.count(b'\xef\xbb\xbf') == 1
    assert response.headers['content-type'] == 'text/csv; charset=utf-8'
    return list(csv.DictReader(io.StringIO(response.content.decode('utf-8-sig'), newline='')))


def assert_matches_report(rows, report):
    assert [r['員工編號'] for r in rows] == [i['code'] for i in report['items']]
    for row, item in zip(rows, report['items']):
        assert row['姓名'] == item['name'] and row['僱用類型'] == (item['employment_type'] or '')
        assert (row['週起日'], row['週迄日']) == (report['week_start'], report['week_end'])
        assert int(row['班次數']) == item['shift_count']
        assert int(row['排定分鐘數']) == item['scheduled_minutes']
        assert abs(Decimal(row['排定時數']) * 60 - item['scheduled_minutes']) < 1
        assert int(row['無法換算班次數']) == item['unparsed_shift_count']
        assert row['每週工時上限'] == ('' if item['weekly_hours_limit'] is None else str(item['weekly_hours_limit']))
        assert row['超過每週上限'] == {None: '', True: '是', False: '否'}[item['exceeds_weekly_hours_limit']]
    assert sum(int(r['班次數']) for r in rows) == report['totals']['shift_count']
    assert sum(int(r['排定分鐘數']) for r in rows) == report['totals']['scheduled_minutes']


def test_export_matches_hours_report(manager):
    person = manager.get('/api/staff').json()['items'][0]
    assert manager.put('/api/staff/' + person['code'], json={**person, 'weekly_hours_limit': 15}).status_code == 200
    assert manager.put('/api/workspace?identity=code', json={'workspace': manager.get('/api/workspace?identity=code').json()['workspace'], 'generate': True}).status_code == 200
    response = manager.get(EXPORT)
    rows = table(response)
    assert_matches_report(rows, manager.get(HOURS).json())
    # 跨日晚班整段計入開始日：甲的早班與晚班共 16 小時；乙的自由文字班別不猜時數。
    assert (rows[0]['排定時數'], rows[0]['超過每週上限'], rows[0]['工時完整']) == ('16.00', '是', '是')
    assert (rows[1]['排定分鐘數'], rows[1]['無法換算班次數'], rows[1]['工時完整']) == ('0', '1', '否')
    assert rows[0]['班表狀態'] == '已排班'
    assert '薪' not in response.content.decode('utf-8-sig')
    assert response.headers['cache-control'] == 'no-store' and response.headers['x-content-type-options'] == 'nosniff'
    disposition = response.headers['content-disposition']
    assert disposition.startswith('attachment; filename="shiftflow-hours-2026-12-07_2026-12-13.csv";')
    assert unquote(disposition.split("filename*=UTF-8''")[1]) == 'ShiftFlow_工時表_2026-12-07_2026-12-13.csv'


@pytest.mark.parametrize('rates', [{'E-001': 183, 'E-002': 200}, {'E-001': 205}, {}])
def test_pay_export_matches_estimate(manager, rates):
    response = manager.post(PAY_EXPORT, json={'hourly_rates': rates})
    rows = table(response)
    assert_matches_report(rows, manager.get(HOURS).json())
    estimate = manager.post(PAY, json={'hourly_rates': rates}).json()
    header = reports_export.PAY_HEADER
    assert [(r[header[0]], r[header[1]]) for r in rows] == [
        (str(i['hourly_rate'] or ''), i['base_pay'] or '') for i in estimate['items']]
    assert sum((Decimal(r[header[1]]) for r in rows if r[header[1]]), Decimal(0)) == Decimal(estimate['total_base_pay'])
    assert 'shiftflow-pay-' in response.headers['content-disposition']
    assert response.headers['cache-control'] == 'no-store'
    # 不保存時薪：之後的工時匯出沒有薪資欄。
    assert header[0] not in table(manager.get(EXPORT))[0]


@pytest.mark.parametrize('name', ['=HYPERLINK("http://x","y")', '+1+1', '-2+3', '@SUM(A1)', '＝1+1', '＠x',
                                  '王,小"明"', '甲\r\n=1+1', '"=1'])
def test_names_are_escaped(name):
    client = signed()
    data = workspace()
    data['workers'][0]['name'] = name
    assert client.put('/api/workspace', json={'workspace': data, 'generate': True}).status_code == 200
    stored = client.get(HOURS).json()['items'][0]['name']
    for response in (client.get(EXPORT), client.post(PAY_EXPORT, json={'hourly_rates': {}})):
        rows = table(response)
        dangerous = stored.startswith(('=', '+', '-', '@', '＝', '＠'))
        assert rows[0]['姓名'] == ("'" + stored if dangerous else stored)
        assert len(rows) == 2 and response.headers['content-disposition'].startswith('attachment; filename="shiftflow-')
        assert response.headers['content-disposition'].endswith('_2026-12-07_2026-12-13.csv')


@pytest.mark.parametrize('value', ['=a', '+a', '-a', '@a', '\ta', '\ra', '\na', '  =a', '　＋a', '－a'])
def test_cell_prefixes(value):
    assert reports_export.cell(value) == "'" + value


def test_cell_plain_values():
    assert [reports_export.cell(v) for v in ('王小明', 'E-001', 'a=b', 0, None, True, False)] == [
        '王小明', 'E-001', 'a=b', 0, '', '是', '否']


def test_empty_and_unsolved_exports():
    client = signed()
    for response in (client.get(EXPORT), client.post(PAY_EXPORT, json={'hourly_rates': {}})):
        assert table(response) == [] and response.content.decode('utf-8-sig').startswith('員工編號,姓名,')
        assert '-empty.csv' in response.headers['content-disposition']
    data = workspace()
    for generate, label in ((False, '尚未排班'), (True, '無可行班表')):
        data['workers'][0]['max'] = 0
        assert client.put('/api/workspace', json={'workspace': data, 'generate': generate}).status_code == 200
        rows = table(client.get(EXPORT))
        assert_matches_report(rows, client.get(HOURS).json())
        assert {r['班表狀態'] for r in rows} == {label} and {r['排定分鐘數'] for r in rows} == {'0'}


def test_largest_week():
    """期間固定一週；以契約上限（100 人、14 種班、7 天、全部跨日）確認匯出完整。"""
    client = signed()
    types = [{'name': f'班{i}', 'time': '12:00–11:59', 'color': 'late'} for i in range(14)]
    data = {'start': '2026-12-28', 'types': types, 'demand': {},
            'workers': [{'name': f'員工{i}', 'max': 100, 'types': [t['name'] for t in types], 'days': list(range(7))}
                        for i in range(100)]}
    assert client.put('/api/workspace', json={'workspace': data}).status_code == 200
    with auth.database() as db:
        stored = json.loads(db.execute('SELECT data FROM workspace').fetchone()['data'])
        codes = [w['code'] for w in stored['workers']]
        days = ['2026-12-28', '2026-12-29', '2026-12-30', '2026-12-31', '2027-01-01', '2027-01-02', '2027-01-03']
        result = {'status': 'feasible', 'assignments': [
            {'shift_id': f"{day}_{t['name']}", 'date': day, 'worker_ids': codes} for day in days for t in types]}
        db.execute('UPDATE workspace SET result=?', (json.dumps(result),))
    response = client.get(EXPORT)
    rows = table(response)
    assert_matches_report(rows, client.get(HOURS).json())
    assert len(rows) == 100 and rows[0]['排定分鐘數'] == str(98 * 1439) and rows[0]['週迄日'] == '2027-01-03'


@pytest.mark.parametrize('query', ['from=2020-01-01&to=2030-12-31', 'period=2026-12', 'store_id=2'])
def test_query_parameters_rejected(manager, query):
    for response in (manager.get(f'{EXPORT}?{query}'), manager.post(f'{PAY_EXPORT}?{query}', json={'hourly_rates': {}})):
        assert response.status_code == 422 and set(response.json()) == {'error'}


@pytest.mark.parametrize('value', [{'hourly_rates': {'E-999': 200}}, {'hourly_rates': {'E-001': 0}}, {}])
def test_pay_export_validation(manager, value):
    response = manager.post(PAY_EXPORT, json=value)
    assert response.status_code == 422 and set(response.json()) == {'error'}


def test_pay_export_body_limit(manager):
    body = b'{' + b' ' * (128 * 1024) + b'}'
    assert manager.post(PAY_EXPORT, content=body, headers={'Content-Type': 'application/json'}).status_code == 413


def test_export_permissions(manager):
    anonymous = TestClient(app)
    assert anonymous.get(EXPORT).status_code == 401
    assert anonymous.post(PAY_EXPORT, json={'hourly_rates': {}}).status_code == 401
    viewer = signed('viewer')
    for response in (viewer.get(EXPORT), viewer.post(PAY_EXPORT, json={'hourly_rates': {}})):
        assert response.status_code == 403 and '甲' not in response.text
    manager.headers['Origin'] = 'https://invalid.example'
    assert manager.post(PAY_EXPORT, json={'hourly_rates': {}}).status_code == 403
    del manager.headers['Origin']
    del manager.headers['X-CSRF-Token']
    assert manager.post(PAY_EXPORT, json={'hourly_rates': {}}).status_code == 403


def test_pay_export_rate_limited(manager):
    for _ in range(60 - len(app.state.write_limiter.hits.get('testclient', []))):
        assert manager.post(PAY_EXPORT, json={'hourly_rates': {}}).status_code == 200
    response = manager.post(PAY_EXPORT, json={'hourly_rates': {}})
    assert response.status_code == 429 and int(response.headers['Retry-After']) >= 1


def test_contract_declares_csv():
    paths = spec()['paths']
    for operation in (paths['/api/reports/hours/export']['get'], paths['/api/reports/pay-estimate/export']['post']):
        assert list(operation['responses']['200']['content']) == ['text/csv']
