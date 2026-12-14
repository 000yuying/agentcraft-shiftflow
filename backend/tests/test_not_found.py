"""瀏覽器 404 頁與既有 JSON／靜態資產契約回歸測試。"""
import pytest
from fastapi.testclient import TestClient
from app.main import app


@pytest.mark.parametrize('path', ['/no-such-page', '/a/b/c', '/api-like'])
def test_browser_not_found(path):
    client = TestClient(app)
    response = client.get(path, headers={'Accept': 'application/xhtml+xml,text/html;q=0.9'})
    assert response.status_code == 404
    assert response.headers['content-type'].startswith('text/html')
    for text in ['ShiftFlow', '找不到這個頁面', '回到本週班表', '回上一頁', '錯誤代碼 404']:
        assert text in response.text
    for asset in ['/app.css', '/tokens.css', '/theme.js']:
        assert f'"{asset}"' in response.text
        assert client.get(asset).status_code == 200
    assert 'href="/"' in response.text


@pytest.mark.parametrize('path,accept', [('/api', 'text/html'), ('/api/unknown', 'text/html'),
                                        ('/a/b/c', 'application/json'), ('/a/b/c', '*/*')])
def test_json_not_found(path, accept):
    response = TestClient(app).get(path, headers={'Accept': accept})
    assert response.status_code == 404
    assert response.json() == {'detail': 'Not Found'}


def test_existing_routes_keep_responses():
    client = TestClient(app)
    headers = {'Accept': 'text/html'}
    assert client.get('/health', headers=headers).json() == {'status': 'ok'}
    ready = client.get('/ready', headers=headers)
    assert ready.status_code in (200, 503)
    assert ready.headers['content-type'].startswith('application/json')
    assert client.get('/docs', headers=headers).status_code == 200
    assert client.get('/openapi.json', headers=headers).json()['openapi'].startswith('3.1.')
