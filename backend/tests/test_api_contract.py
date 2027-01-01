"""從 FastAPI 實際路由雙向核對 JSON API；文件及靜態頁面不列入。"""
import importlib
import json
from pathlib import Path
import pytest
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient
from app import main


def test_contract_routes():
    spec = json.loads(Path('contracts/openapi.json').read_text())
    assert spec['openapi'].startswith('3.1.')
    assert spec['servers'] == [{'url': '/'}]
    # 明確排除傳回 HTML／JS／CSS 的頁面與文件本身，避免以
    # include_in_schema 篩選而漏掉未公開在自動文件的 JSON API。
    # Mount 僅提供 Swagger 靜態資產；框架自動 HEAD／OPTIONS 不列入。
    pages = {'/', '/login', '/app.js', '/vue.js', '/tokens.css', '/app.css',
             '/schedule-model.js', '/theme.js', '/demo.js', '/publish.js', '/docs', '/openapi.json',
             '/fonts/inter-latin-wght-normal.woff2'}
    actual = {(route.path, method.lower()) for route in main.app.routes
              if isinstance(route, APIRoute) and route.path not in pages
              for method in route.methods if method not in {'HEAD', 'OPTIONS'}}
    methods = {'get', 'post', 'put', 'patch', 'delete', 'head', 'options', 'trace'}
    declared = {(path, method) for path, item in spec['paths'].items()
                for method in item if method in methods}
    assert actual == declared, f'實作缺少：{declared-actual}；規格缺少：{actual-declared}'


@pytest.mark.parametrize('environment', ['development', 'production'])
def test_local_docs(environment, monkeypatch):
    monkeypatch.setenv('SHIFTFLOW_ENV', environment)
    importlib.reload(main)
    try:
        client = TestClient(main.app)
        paths = ['/docs', '/openapi.json', '/docs/assets/swagger-ui.css', '/docs/assets/swagger-ui-bundle.js', '/docs/assets/favicon-32x32.png']
        if environment == 'production':
            for path in paths + ['/redoc']:
                assert client.get(path).status_code == 404
        else:
            for path in paths:
                assert client.get(path).status_code == 200
            html = client.get('/docs').text
            assert 'cdn.jsdelivr.net' not in html and 'https://' not in html
            assert '/docs/assets/swagger-ui-bundle.js' in html
            assert client.get('/openapi.json').json() == json.loads(Path('contracts/openapi.json').read_text())
    finally:
        monkeypatch.setenv('SHIFTFLOW_ENV', 'development')
        importlib.reload(main)


def test_staff_schema_matches_models():
    from app.staff import StaffInput, StaffRecord
    spec = json.loads(Path('contracts/openapi.json').read_text())
    for model in (StaffInput, StaffRecord):
        actual = model.model_json_schema(ref_template='#/components/schemas/{model}')
        declared = spec['components']['schemas'][model.__name__]
        assert set(actual['properties']) == set(declared['properties'])
        assert actual['required'] == declared['required']
        for name, value in actual['properties'].items():
            assert value == {k: v for k, v in declared['properties'][name].items() if k != 'description'}
