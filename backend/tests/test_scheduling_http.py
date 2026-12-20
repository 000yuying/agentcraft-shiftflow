from fastapi.testclient import TestClient
from app.main import app
client = TestClient(app)
payload = {"shifts":[{"id":"day","date":"2026-12-07","demand":1}],"workers":[{"id":"worker","max_shifts":1,"available":["day"]}]}
def test_solver_uses_real_constraints():
    response = client.post('/api/schedules/solve', json=payload)
    assert response.status_code == 200
    assert response.json()['assignments'][0]['worker_ids'] == ['worker']
    response = client.post('/api/schedules/solve', json=dict(payload, workers=[dict(payload['workers'][0], max_shifts=0)]))
    assert response.json()['status'] == 'infeasible'
    assert response.json()['assignments'] == []
def test_rejects_malformed_cross_origin_and_oversize():
    assert client.post('/api/schedules/solve', content='{').status_code == 422
    assert client.post('/api/schedules/solve', json=payload, headers={'Origin':'https://outside.invalid'}).status_code == 403
    assert client.post('/api/schedules/solve', content='x'*131073).status_code == 413
def test_ui_and_local_vue_available():
    for path in ['/', '/app.js', '/vue.js']:
        assert client.get(path).status_code == 200


def test_new_frontend_assets_available():
    for path, media_type in [('/tokens.css', 'text/css'), ('/app.css', 'text/css'),
                             ('/schedule-model.js', 'text/javascript'), ('/theme.js', 'text/javascript'),
                             ('/fonts/inter-latin-wght-normal.woff2', 'font/woff2')]:
        response = client.get(path)
        assert response.status_code == 200
        assert response.headers['content-type'].startswith(media_type)
    assert client.get('/node_modules/vue/package.json').status_code == 404
