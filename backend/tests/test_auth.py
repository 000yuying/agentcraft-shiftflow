import subprocess
import sys
import time
import pytest
from fastapi.testclient import TestClient
from app import auth
from app.main import app
PASSWORD = 'synthetic-test-password'

def cli(password=PASSWORD, confirmation=PASSWORD):
    return subprocess.run([sys.executable, '-m', 'app.account_cli', '--password-stdin'], input=f'synthetic\nmanager\n{password}\n{confirmation}\n', text=True, capture_output=True)

def seed(env_password=PASSWORD):
    import os
    env = {**os.environ, 'SHIFTFLOW_DEMO_PASSWORD': env_password}
    return subprocess.run([sys.executable, '-m', 'app.account_cli', '--seed-demo'], env=env, text=True, capture_output=True)

def test_seed_demo_idempotent():
    first, second = seed(), seed()
    assert first.returncode == 0 and second.returncode == 0
    assert second.stdout.count('略過') == 2
    with auth.database() as db:
        rows = db.execute('SELECT username, role FROM users ORDER BY role').fetchall()
    assert [tuple(r) for r in rows] == [('manager@test.com', 'manager'), ('viewer@test.com', 'viewer')]
    assert auth.login('viewer@test.com', PASSWORD, '127.0.0.1')[1] == 200

def test_seed_demo_rejects_short_password():
    result = seed('short')
    assert result.returncode == 1
    assert '12' in result.stderr

def signed(role='manager'):
    auth.create_user(role, role, PASSWORD)
    client = TestClient(app)
    response = client.post('/api/auth/login', json={'username':role,'password':PASSWORD})
    assert response.status_code == 200
    assert 'HttpOnly' in response.headers['set-cookie']
    assert 'SameSite=strict' in response.headers['set-cookie']
    client.headers['X-CSRF-Token'] = client.get('/api/auth/me').json()['csrf']
    return client

def test_cli_creation_persistence_hash():
    result = cli()
    assert result.returncode == 0
    assert PASSWORD not in result.stdout + result.stderr
    with auth.database() as db:
        row = db.execute('SELECT * FROM users').fetchone()
        assert row['password_hash'] != PASSWORD
    assert TestClient(app).post('/api/auth/login', json={'username':'synthetic','password':PASSWORD}).status_code == 200

@pytest.mark.parametrize('password,confirmation,message',[('short','short','12'),(PASSWORD,'other','不一致')])
def test_cli_invalid(password,confirmation,message):
    result = cli(password,confirmation)
    assert result.returncode == 1
    assert message in result.stderr

def test_duplicate():
    assert cli().returncode == 0
    result = cli()
    assert result.returncode == 1
    assert '已存在' in result.stderr

def test_interactive_no_echo(monkeypatch):
    from app import account_cli
    answers = iter(['interactive','viewer'])
    passwords = iter([PASSWORD,PASSWORD])
    monkeypatch.setattr(sys,'argv',['account_cli'])
    monkeypatch.setattr('builtins.input',lambda _:next(answers))
    monkeypatch.setattr(account_cli,'getpass',lambda _:next(passwords))
    assert account_cli.main() == 0

def test_logout_revokes():
    client = signed()
    token = client.cookies.get(auth.COOKIE)
    with auth.database() as db:
        assert db.execute('SELECT token_hash FROM sessions').fetchone()[0] != token
    assert client.post('/api/auth/logout').status_code == 200
    client.cookies.set(auth.COOKIE,token)
    assert client.get('/api/auth/me').status_code == 401

def test_generic_error():
    auth.create_user('existing','viewer',PASSWORD)
    client = TestClient(app)
    responses = [client.post('/api/auth/login',json={'username':name,'password':'wrong'}) for name in ['existing','missing']]
    assert [r.status_code for r in responses] == [401,401]
    assert responses[0].json() == responses[1].json()

def test_unauthenticated():
    client = TestClient(app)
    assert client.get('/',follow_redirects=False).headers['location'] == '/login'
    for path in ['/api/schedules/solve','/api/schedules/save']:
        assert client.post(path,json={}).status_code == 401
    assert client.get('/api/schedules/latest').status_code == 401

def test_viewer_forbidden():
    client = signed('viewer')
    assert client.get('/api/schedules/latest').status_code == 200
    for path in ['/api/schedules/solve','/api/schedules/save']:
        assert client.post(path,json={}).status_code == 403

def test_csrf_origin():
    client = signed()
    assert client.post('/api/auth/logout',headers={'X-CSRF-Token':''}).status_code == 403
    assert client.post('/api/auth/logout',headers={'Origin':'https://outside.invalid'}).status_code == 403
    assert TestClient(app).post('/api/auth/login',json={},headers={'Origin':'https://outside.invalid'}).status_code == 403

def test_rate_limit_expiry(monkeypatch):
    client = TestClient(app)
    for _ in range(5):
        assert client.post('/api/auth/login',json={'username':'missing','password':PASSWORD}).status_code == 401
    assert client.post('/api/auth/login',json={'username':'other','password':PASSWORD}).status_code == 429
    future = time.time()+61
    monkeypatch.setattr(auth.time,'time',lambda:future)
    assert client.post('/api/auth/login',json={'username':'missing','password':PASSWORD}).status_code == 401

def test_session_expiry(monkeypatch):
    client = signed()
    future = time.time()+auth.SESSION_SECONDS+1
    monkeypatch.setattr(auth.time,'time',lambda:future)
    assert client.get('/api/auth/me').status_code == 401

def test_save_view():
    from test_scheduling_http import payload
    manager = signed()
    assert manager.post('/api/schedules/save',json=payload).status_code == 200
    value = signed('viewer').get('/api/schedules/latest').json()
    assert value['payload'] == payload
    assert value['result']['assignments'][0]['worker_ids'] == ['worker']
