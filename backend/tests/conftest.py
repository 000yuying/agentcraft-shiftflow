import secrets
import pytest
from app import auth

@pytest.fixture(autouse=True)
def isolated_auth(tmp_path, monkeypatch, request):
    from app.main import app
    from test_auth import app as initial_app
    for instance in (app, initial_app):
        instance.state.write_limiter.hits.clear()
    monkeypatch.setenv('SHIFTFLOW_AUTH_DB', str(tmp_path / 'auth.sqlite3'))
    if request.module.__name__.endswith('test_scheduling_http'):
        password = secrets.token_urlsafe(24)
        auth.create_user('regression', 'manager', password)
        token, _ = auth.login('regression', password, 'regression')
        client = request.module.client
        client.cookies.set(auth.COOKIE, token)
        client.headers['X-CSRF-Token'] = auth.session(token)['csrf']
        yield
        client.cookies.clear()
        client.headers.pop('X-CSRF-Token', None)
    else:
        yield
