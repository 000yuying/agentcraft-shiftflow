"""SHIFT-S013 公開示範模式：/api/demo、示範重置、受信任 proxy 與寫入限流。"""
import json
import subprocess
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from starlette.requests import Request
from app import auth, demo, main, staff
from app.auth_http import WriteLimiter
from app.proxy import client_ip, trusted_proxies

PASSWORD = 'demo-password-for-tests'


def request_from(peer, *forwarded):
    headers = [(b'x-forwarded-for', value.encode()) for value in forwarded]
    return Request({'type': 'http', 'client': (peer, 1234), 'headers': headers})


@pytest.fixture
def demo_on(monkeypatch):
    monkeypatch.setenv('SHIFTFLOW_DEMO_MODE', 'true')
    monkeypatch.setenv('SHIFTFLOW_DEMO_PASSWORD', PASSWORD)


def test_demo_api_off_returns_404_without_password(monkeypatch):
    monkeypatch.setenv('SHIFTFLOW_DEMO_PASSWORD', PASSWORD)
    for value in (None, '', 'false'):
        if value is None:
            monkeypatch.delenv('SHIFTFLOW_DEMO_MODE', raising=False)
        else:
            monkeypatch.setenv('SHIFTFLOW_DEMO_MODE', value)
        response = TestClient(main.app).get('/api/demo')
        assert response.status_code == 404 and PASSWORD not in response.text


def test_demo_api_on_returns_accounts(demo_on, monkeypatch):
    monkeypatch.setenv('SHIFTFLOW_DEMO_RESET_MINUTES', '30')
    response = TestClient(main.app).get('/api/demo')
    assert response.status_code == 200 and response.headers['cache-control'] == 'no-store'
    body = response.json()
    assert body['reset_minutes'] == 30 and body['password'] == PASSWORD
    assert [(a['email'], a['role']) for a in body['accounts']] == [('manager@test.com', 'manager'), ('viewer@test.com', 'viewer')]
    monkeypatch.setenv('SHIFTFLOW_DEMO_PASSWORD', 'short')
    assert TestClient(main.app).get('/api/demo').json()['password'] is None


def test_demo_reset_gates(monkeypatch):
    monkeypatch.delenv('SHIFTFLOW_DEMO_MODE', raising=False)
    monkeypatch.setenv('SHIFTFLOW_DEMO_PASSWORD', PASSWORD)
    with pytest.raises(ValueError):
        demo.reset()
    monkeypatch.setenv('SHIFTFLOW_DEMO_MODE', 'true')
    monkeypatch.setenv('SHIFTFLOW_DEMO_PASSWORD', 'short')
    with pytest.raises(ValueError):
        demo.reset()
    with auth.database() as db:
        assert db.execute('SELECT COUNT(*) FROM users').fetchone()[0] == 0


def test_demo_reset_clears_visitor_data_and_is_repeatable(demo_on):
    auth.create_user('visitor@example.test', 'manager', 'visitor-password-123')
    auth.login('visitor@example.test', 'wrong-password-123', '203.0.113.9')
    with auth.database() as db:
        db.execute("INSERT INTO workspace VALUES (1, '{}', NULL)")
        db.execute("INSERT INTO schedules VALUES (1, '{}', '{}')")
    for _ in range(2):
        assert '2 個帳號' in demo.reset()
        with auth.database() as db:
            assert [r[0] for r in db.execute('SELECT username FROM users ORDER BY username')] == ['manager@test.com', 'viewer@test.com']
            assert db.execute('SELECT COUNT(*) FROM attempts').fetchone()[0] == 0
            assert db.execute('SELECT COUNT(*) FROM schedules').fetchone()[0] == 0
            row = db.execute('SELECT data, result FROM workspace').fetchone()
            saved = json.loads(row[0])
            # 重置時就配發固定編號，檢視者帳號才能連到示範員工。
            assert [w.pop('code') for w in saved['workers']] == [f'E-{i:03d}' for i in range(1, 13)]
            assert saved == demo.workspace()
            linked = [w for w in staff.records(db) if w['account_username']]
            assert [(w['name'], w['account_username'], w['account_status']) for w in linked] == [(demo.DEMO_EMPLOYEE, 'viewer@test.com', 'active')]
            assert json.loads(row[1])['status'] == 'feasible'
    token, status = auth.login('manager@test.com', PASSWORD, '203.0.113.9')
    assert status == 200 and auth.session(token)['role'] == 'manager'


def test_demo_workspace_matches_frontend():
    script = "import { demoWorkspace } from './schedule-model.js'; console.log(JSON.stringify(demoWorkspace()));"
    output = subprocess.run(['node', '--input-type=module', '-e', script], cwd=Path(__file__).resolve().parents[2] / 'frontend',
                            capture_output=True, text=True, check=True).stdout
    assert json.loads(output) == demo.workspace()


def test_trusted_proxies_parse():
    assert trusted_proxies('') == ()
    assert len(trusted_proxies('172.30.0.10/32, 10.0.0.0/8')) == 2
    for bad in ('*', 'not-an-ip', '172.30.0.10/33'):
        with pytest.raises(ValueError):
            trusted_proxies(bad)


def test_client_ip_uses_forwarded_only_from_trusted_peer():
    networks = trusted_proxies('172.30.0.10/32')
    # 受信任 peer：取最右側不受信任位址，偽造左側無效。
    assert client_ip(request_from('172.30.0.10', '198.51.100.1, 203.0.113.7'), networks) == '203.0.113.7'
    assert client_ip(request_from('172.30.0.10', '198.51.100.1', '203.0.113.8'), networks) == '203.0.113.8'
    # 未受信任或未設定：忽略標頭。
    assert client_ip(request_from('192.0.2.5', '203.0.113.7'), networks) == '192.0.2.5'
    assert client_ip(request_from('172.30.0.10', '203.0.113.7'), ()) == '172.30.0.10'


def test_login_throttle_counts_each_visitor_behind_proxy(monkeypatch):
    monkeypatch.setenv('TRUSTED_PROXIES', '172.30.0.10/32')
    auth.create_user('person@example.test', 'viewer', 'person-password-123')
    networks = trusted_proxies()
    first, second = (client_ip(request_from('172.30.0.10', ip), networks) for ip in ('203.0.113.1', '203.0.113.2'))
    for _ in range(20):
        auth.login('nobody', 'wrong-password-123', first)
    assert auth.login('nobody', 'wrong-password-123', first)[1] == 429
    assert auth.login('person@example.test', 'person-password-123', second)[1] == 200


def test_invalid_trusted_proxies_fail_startup(monkeypatch):
    import importlib
    monkeypatch.setenv('TRUSTED_PROXIES', '*')
    with pytest.raises(ValueError):
        importlib.reload(main)
    monkeypatch.delenv('TRUSTED_PROXIES')
    importlib.reload(main)


def test_write_limiter_per_ip():
    limiter = WriteLimiter(limit=3, window=60)
    assert [limiter.check('a', now=0) for _ in range(3)] == [0, 0, 0]
    assert limiter.check('a', now=1) == 59
    assert limiter.check('b', now=1) == 0
    assert limiter.check('a', now=60) == 0


def test_write_api_returns_429_with_retry_after(demo_on):
    demo.reset()
    client = TestClient(main.app)
    response = client.post('/api/auth/login', json={'username': 'manager@test.com', 'password': PASSWORD})
    assert response.status_code == 200
    csrf = auth.session(client.cookies.get(auth.COOKIE))['csrf']
    main.app.state.write_limiter.hits.clear()
    body = {'workspace': demo.workspace(), 'generate': False}
    codes = [client.put('/api/workspace', json=body, headers={'X-CSRF-Token': csrf}).status_code for _ in range(61)]
    assert codes[:60] == [200] * 60 and codes[60] == 429
    main.app.state.write_limiter.hits.clear()


def test_public_url_origin_allows_tunnel_writes(demo_on, monkeypatch):
    monkeypatch.setenv('SHIFTFLOW_PUBLIC_URL', 'https://shiftflow.example.test')
    demo.reset()
    client = TestClient(main.app)
    origin = {'Origin': 'https://shiftflow.example.test'}
    assert client.post('/api/auth/login', json={'username': 'manager@test.com', 'password': PASSWORD}, headers=origin).status_code == 200
    assert client.post('/api/auth/login', json={'username': 'manager@test.com', 'password': PASSWORD}, headers={'Origin': 'https://evil.example.test'}).status_code == 403
