"""登入 HTTP 邊界及同來源／CSRF 授權。"""
import hmac
import json
import math
import threading
import time
from collections import deque
from fastapi import Request
from fastapi.responses import JSONResponse, RedirectResponse, FileResponse
from starlette.concurrency import run_in_threadpool
from . import auth, demo
from .local_config import public_url, valid_origin
from .proxy import client_ip, trusted_proxies

WRITE_LIMIT = 60
WRITE_PATHS = ('/api/workspace', '/api/schedules/solve', '/api/schedules/save')


class WriteLimiter:
    """寫入 API 每個訪客 IP 每分鐘最多 60 次（單一程序記憶體計數）。"""

    def __init__(self, limit=WRITE_LIMIT, window=60):
        self.limit, self.window, self.hits, self.lock = limit, window, {}, threading.Lock()

    def check(self, key, now=None):
        """回傳 0 表示放行，否則為需等待的秒數。"""
        now = time.monotonic() if now is None else now
        with self.lock:
            hits = self.hits.setdefault(key, deque())
            while hits and hits[0] <= now - self.window:
                hits.popleft()
            if len(hits) >= self.limit:
                return max(1, math.ceil(hits[0] + self.window - now))
            hits.append(now)
            if len(self.hits) > 10000:
                for stale in [k for k, v in self.hits.items() if not v or v[-1] <= now - self.window]:
                    del self.hits[stale]
            return 0


def install(app, frontend):
    networks = trusted_proxies()  # 無效設定在啟動時就失敗
    limiter = WriteLimiter()
    app.state.write_limiter = limiter

    @app.middleware('http')
    async def protect(request: Request, call_next):
        path = request.url.path
        protected = path == '/' or path.startswith(('/api/publications', '/api/notifications', '/api/availability', '/api/reports', '/api/leave-requests', '/api/attendance', '/api/leave-rules')) or (path.startswith('/api/schedules') or (path == '/api/workspace' or path.startswith('/api/staff'))) or path in ('/api/auth/me', '/api/auth/logout')
        user = None
        protected = protected or path.startswith('/api/stores')
        if protected:
            user = await run_in_threadpool(auth.session, request.cookies.get(auth.COOKIE, ''))
            if not user:
                return RedirectResponse('/login', status_code=303) if path == '/' else JSONResponse({'error': '請先登入。'}, status_code=401)
            request.state.user = dict(user)
        if (path.startswith('/api/staff') or path.startswith('/api/reports')) and user and user['role'] != 'manager':
            return JSONResponse({'error': '需要排班管理者權限。'}, status_code=403)
        if request.method not in ('GET', 'HEAD', 'OPTIONS'):
            if not valid_origin(request):
                return JSONResponse({'error': '僅允許同來源操作。'}, status_code=403)
            if user and not hmac.compare_digest(request.headers.get('x-csrf-token', ''), user['csrf']):
                return JSONResponse({'error': '請重新整理後再試。'}, status_code=403)
            if (path.startswith('/api/schedules') or (path == '/api/workspace' or path.startswith('/api/staff'))) and user and user['role'] != 'manager':
                return JSONResponse({'error': '需要排班管理者權限。'}, status_code=403)
            if path in WRITE_PATHS or path.startswith(('/api/staff', '/api/availability', '/api/publications', '/api/notifications', '/api/reports', '/api/leave-requests', '/api/attendance')):
                wait = limiter.check(client_ip(request, networks))
                if wait:
                    return JSONResponse({'error': f'操作太頻繁，請 {wait} 秒後再試。'}, status_code=429, headers={'Retry-After': str(wait)})
        response = await call_next(request)
        if protected or path == '/login' or path.startswith('/api/auth') or path == '/api/demo':
            response.headers['Cache-Control'] = 'no-store'
            response.headers['X-Frame-Options'] = 'DENY'
        return response

    @app.get('/api/demo')
    def demo_info():
        value = demo.info()
        return JSONResponse(value) if value else JSONResponse({'error': '找不到資源。'}, status_code=404)

    @app.get('/login', include_in_schema=False)
    def login_page():
        return FileResponse(frontend / 'login.html')

    @app.post('/api/auth/login')
    async def login(request: Request):
        if request.headers.get('content-type', '').split(';')[0].strip().lower() != 'application/json':
            return JSONResponse({'error': '請使用 JSON。'}, status_code=415)
        body = bytearray()
        async for chunk in request.stream():
            body.extend(chunk)
            if len(body) > 8192:
                return JSONResponse({'error': '輸入過長。'}, status_code=413)
        try:
            value = json.loads(body)
            username, password = value['username'], value['password']
            if not isinstance(username, str) or not isinstance(password, str) or len(username) > 254 or len(password) > 1024:
                raise ValueError()
        except (ValueError, KeyError, TypeError):
            return JSONResponse({'error': '帳號或密碼不正確。'}, status_code=401)
        token, status = await run_in_threadpool(auth.login, username, password, client_ip(request, networks))
        if status == 429:
            return JSONResponse({'error': f'嘗試次數過多，請 {token} 秒後再試。'}, status_code=429, headers={'Retry-After': str(token)})
        if status != 200:
            return JSONResponse({'error': '帳號或密碼不正確。'}, status_code=status)
        # 重新登入時撤銷原本工作階段。
        with auth.database() as db:
            db.execute('DELETE FROM sessions WHERE token_hash=?', (auth.digest(request.cookies.get(auth.COOKIE, '')),))
        response = JSONResponse({'status': 'ok'})
        response.set_cookie(auth.COOKIE, token, httponly=True, samesite='strict', secure=request.url.scheme == 'https' or public_url().startswith('https://'), max_age=auth.SESSION_SECONDS)
        return response

    @app.get('/api/auth/me')
    def me(request: Request):
        return request.state.user

    @app.post('/api/auth/logout')
    def logout(request: Request):
        with auth.database() as db:
            db.execute('DELETE FROM sessions WHERE token_hash=?', (auth.digest(request.cookies.get(auth.COOKIE, '')),))
        response = JSONResponse({'status': 'ok'})
        response.delete_cookie(auth.COOKIE)
        return response
