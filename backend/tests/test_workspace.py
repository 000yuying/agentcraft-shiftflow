"""工作區以真實隔離 SQLite 驗證保存、授權、升級與結果同步。"""
import copy
import json
import os
import sqlite3
import pytest
from fastapi.testclient import TestClient
from app.main import app
from test_auth import signed


def workspace():
    return {'start': '2026-12-07', 'workers': [{'name': '測試員工', 'max': 5, 'types': ['早班'], 'days': [0, 1]}],
            'types': [{'name': '早班', 'time': '07:00–15:00', 'color': 'rose'}], 'demand': {'2026-12-07_早班': 1}}


def test_workspace_authentication():
    client = TestClient(app)
    assert client.get('/api/workspace').status_code == 401
    assert client.put('/api/workspace', json={}).status_code == 401
    viewer = signed('viewer')
    assert viewer.get('/api/workspace').json() == {'workspace': None, 'result': None}
    assert viewer.put('/api/workspace', json={'workspace': workspace()}).status_code == 403


def test_workspace_roundtrip_and_generated_result():
    client = signed()
    w = workspace()
    assert client.put('/api/workspace', json={'workspace': w}).json() == {'workspace': w, 'result': None}
    generated = client.put('/api/workspace', json={'workspace': w, 'generate': True})
    assert generated.status_code == 200
    assert generated.json()['result']['status'] == 'feasible'
    assert signed('viewer').get('/api/workspace').json() == generated.json()
    # 不可行的草稿仍可保存，且不會留下過期結果。
    w['workers'][0]['max'] = 0
    assert client.put('/api/workspace', json={'workspace': w}).json() == {'workspace': w, 'result': None}
    generated = client.put('/api/workspace', json={'workspace': w, 'generate': True}).json()
    assert generated['result']['status'] == 'infeasible'
    assert client.get('/api/workspace').json() == generated
    empty = {'start': '2026-12-07', 'workers': [], 'types': [], 'demand': {}}
    assert client.put('/api/workspace', json={'workspace': empty}).status_code == 200
    assert client.get('/api/workspace').json()['workspace'] == empty


@pytest.mark.parametrize('mutate', [
    lambda w: w.update(start='2026-02-30'),
    lambda w: w.update(start='9999-12-31'),
    lambda w: w.update(workers=w['workers'] * 101),
    lambda w: w.update(types=w['types'] * 15),
    lambda w: w['types'][0].update(color='red'),
    lambda w: w['types'][0].update(time='x' * 81),
    lambda w: w['workers'][0].update(max=True),
    lambda w: w['workers'][0].update(days=[7]),
    lambda w: w['workers'][0].update(days=[0, 0]),
    lambda w: w['workers'][0].update(types=['不存在']),
    lambda w: w['demand'].update({'2026-12-07_早班': 101}),
    lambda w: w['demand'].update({'2026-12-08_不存在': 1}),
    lambda w: w['demand'].update({'2027-12-07_早班': 1}),
    lambda w: w.update(result={}),
])
def test_workspace_invalid_keeps_saved(mutate):
    client = signed()
    w = workspace()
    client.put('/api/workspace', json={'workspace': w})
    invalid = copy.deepcopy(w)
    mutate(invalid)
    assert client.put('/api/workspace', json={'workspace': invalid}).status_code == 422
    assert client.get('/api/workspace').json()['workspace'] == w


def test_workspace_boundaries():
    client = signed()
    for body in ['{', '[]', 'null']:
        assert client.put('/api/workspace', content=body).status_code == 422
    assert client.put('/api/workspace', content='x' * 131073).status_code == 413
    assert client.put('/api/workspace', json={'workspace': workspace()}, headers={'Origin': 'https://outside.invalid'}).status_code == 403
    assert client.put('/api/workspace', json={'workspace': workspace()}, headers={'X-CSRF-Token': ''}).status_code == 403
    assert client.get('/api/workspace').headers['cache-control'] == 'no-store'


def test_existing_database_upgrade_preserves_schedule():
    with sqlite3.connect(os.environ['SHIFTFLOW_AUTH_DB']) as db:
        db.execute('CREATE TABLE schedules (id INTEGER PRIMARY KEY CHECK(id=1), payload TEXT NOT NULL, result TEXT NOT NULL)')
        db.execute('INSERT INTO schedules VALUES (1,?,?)', (json.dumps({'old': True}), json.dumps({'status': 'feasible'})))
    client = signed()
    assert client.get('/api/workspace').json()['workspace'] is None
    assert client.put('/api/workspace', json={'workspace': workspace()}).status_code == 200
    assert client.get('/api/schedules/latest').json() == {'payload': {'old': True}, 'result': {'status': 'feasible'}}
