"""SHIFT-S072：目前開放週選取、登入權限與回應契約。"""
import json
from datetime import datetime, timezone
from pathlib import Path
from fastapi.testclient import TestClient
from app import auth, availability
from app.main import app
from test_auth import signed

PATH = '/api/availability/windows/current'
EMPTY = {'week_start': None, 'deadline': None, 'open': False}


def test_current_window_selection_and_contract(monkeypatch):
    monkeypatch.setattr(availability, 'now', lambda: datetime(2026, 12, 20, 9, tzinfo=timezone.utc))
    manager, viewer = signed(), signed('viewer')  # 不需要員工連結
    assert viewer.get(PATH).json() == EMPTY
    windows = [('2026-12-21', '2026-12-20T09:00:00Z'),  # 截止當下
               ('2026-12-22', '2026-12-20T08:59:59Z'),
               ('2026-12-23', '2026-12-20T18:00:00+08:00'),  # 10:00 UTC
               ('2026-12-30', '2026-12-20T09:30:00Z')]  # 字串排序會選錯
    for week, deadline in windows:
        assert manager.put(f'/api/availability/{week}/window', json={'deadline': deadline}).status_code == 200
    response = viewer.get(PATH)
    assert response.status_code == 200
    assert response.json() == {'week_start': '2026-12-30', 'deadline': '2026-12-20T09:30:00+00:00', 'open': True}
    assert manager.get(PATH).json() == response.json()
    assert 'no-store' in response.headers['cache-control']
    spec = json.loads(Path('contracts/openapi.json').read_text())
    operation = spec['paths'][PATH]['get']
    assert operation['security'] == spec['paths']['/api/availability/{week_start}/window']['get']['security']
    name = operation['responses']['200']['content']['application/json']['schema']['$ref'].split('/')[-1]
    schema = spec['components']['schemas'][name]
    assert set(response.json()) == set(schema['properties']) == set(schema['required'])
    assert {'type': 'null'} in schema['properties']['week_start']['anyOf']
    monkeypatch.setattr(availability, 'now', lambda: datetime(2026, 12, 20, 10, tzinfo=timezone.utc))
    assert viewer.get(PATH).json() == EMPTY
    # 唯讀查詢不改設定或新增報班。
    with auth.database() as db:
        assert db.execute('SELECT count(*) FROM availability_windows').fetchone()[0] == 4
        assert db.execute('SELECT count(*) FROM availabilities').fetchone()[0] == 0
    assert viewer.get('/api/availability/2026-12-23/window').json()['week_start'] == '2026-12-23'
    assert manager.get('/api/availability/2026-12-23').status_code == 200


def test_current_window_login_and_disabled():
    assert TestClient(app).get(PATH).status_code == 401
    viewer = signed('viewer')
    from test_staff import seed
    manager = signed()
    person = seed(manager)
    person.update(account_username='viewer', account_status='disabled')
    assert manager.put('/api/staff/' + person['code'], json=person).status_code == 200
    assert viewer.get(PATH).status_code == 401


def test_same_deadline_has_stable_week_order(monkeypatch):
    monkeypatch.setattr(availability, 'now', lambda: datetime(2026, 12, 20, 9, tzinfo=timezone.utc))
    manager = signed()
    for week in ['2026-12-30', '2026-12-23']:
        assert manager.put(f'/api/availability/{week}/window', json={'deadline': '2026-12-20T10:00:00Z'}).status_code == 200
    assert manager.get(PATH).json()['week_start'] == '2026-12-23'
