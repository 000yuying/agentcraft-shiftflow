"""本機設定與 HTTP Origin 的整合回歸。"""
import importlib.util
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from app import local_config
from app.main import app


@pytest.fixture(autouse=True)
def clean_port(monkeypatch):
    monkeypatch.delenv('APP_PORT', raising=False)


def test_missing_file_defaults(tmp_path):
    assert local_config.app_port(tmp_path / 'missing') == local_config.DEFAULT_APP_PORT


def test_env_file_and_process_priority(tmp_path, monkeypatch):
    path = tmp_path / '.env'
    path.write_text('DATABASE_URL=\nexport APP_PORT="9234" # 本機\n')
    assert local_config.app_port(path) == 9234
    monkeypatch.setenv('APP_PORT', '9345')
    assert local_config.app_port(path) == 9345


@pytest.mark.parametrize('value', ['', '0', '65536', 'abc', '-1', '12.5', '１２'])
def test_invalid_port(value, monkeypatch, tmp_path):
    monkeypatch.setenv('APP_PORT', value)
    with pytest.raises(ValueError, match='APP_PORT'):
        local_config.app_port(tmp_path / 'missing')


@pytest.mark.parametrize('source', ['default', 'file', 'process'])
def test_derived_url_and_http_origin(source, tmp_path, monkeypatch):
    port = None if source == 'default' else '9234'
    monkeypatch.setattr(local_config, 'BACKEND', tmp_path)
    if source == 'file':
        (tmp_path / '.env').write_text(f'APP_PORT={port}\n')
    elif source == 'process':
        monkeypatch.setenv('APP_PORT', port)
    configured = int(port) if port else local_config.DEFAULT_APP_PORT
    assert local_config.base_url() == f'http://127.0.0.1:{configured}'
    assert local_config.allowed_origins() == {
        f'http://127.0.0.1:{configured}', f'http://localhost:{configured}'
    }
    for host in ['127.0.0.1', 'localhost']:
        url = f'http://{host}:{configured}'
        client = TestClient(app, base_url=url)
        # 空 JSON 會到達登入驗證；來源遭拒則先回 403。
        assert client.post('/api/auth/login', json={}, headers={'Origin': url}).status_code == 401
        for origin in [f'http://{host}:{configured + 1}', 'http://outside.invalid', f'https://{host}:{configured}']:
            assert client.post('/api/auth/login', json={}, headers={'Origin': origin}).status_code == 403
    # 即使 Host 與 Origin 相符，任意主機或錯誤埠仍拒絕。
    for url in ['http://outside.invalid', f'http://localhost:{configured + 1}']:
        assert TestClient(app, base_url=url).post('/api/auth/login', json={}, headers={'Origin': url}).status_code == 403
    assert TestClient(app, base_url=f'http://localhost:{configured}').post(
        '/api/auth/login', json={}, headers={'Origin': local_config.base_url()}
    ).status_code == 403


def test_serve_uses_configured_port(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location('serve', Path('scripts/serve.py'))
    serve = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(serve)
    monkeypatch.setenv('APP_PORT', '9234')
    monkeypatch.delenv('APP_HOST', raising=False)
    calls = []
    monkeypatch.setattr('uvicorn.run', lambda *args, **kwargs: calls.append((args, kwargs)))
    monkeypatch.chdir(tmp_path)
    serve.main()
    # 預設只聽本機；proxy 標頭改由 TRUSTED_PROXIES 判斷，不交給 uvicorn（SHIFT-S013）。
    assert calls == [(('app.main:app',), {'host': '127.0.0.1', 'port': 9234, 'proxy_headers': False})]
    monkeypatch.setenv('APP_HOST', '0.0.0.0')
    serve.main()
    assert calls[-1][1]['host'] == '0.0.0.0'
