"""登入 HTTP 邊界及同來源／CSRF 授權。"""
import hmac
import json
from fastapi import Request
from fastapi.responses import JSONResponse, RedirectResponse, FileResponse
from starlette.concurrency import run_in_threadpool
from . import auth


def install(app, frontend):
    @app.middleware('http')
    async def protect(request: Request, call_next):
        path = request.url.path
        protected = path == '/' or (path.startswith('/api/schedules') or path == '/api/workspace') or path in ('/api/auth/me', '/api/auth/logout')
        user = None
        if protected:
            user = await run_in_threadpool(auth.session, request.cookies.get(auth.COOKIE, ''))
            if not user:
                return RedirectResponse('/login', status_code=303) if path == '/' else JSONResponse({'error': '請先登入。'}, status_code=401)
            request.state.user = dict(user)
        if request.method not in ('GET', 'HEAD', 'OPTIONS'):
            origin = request.headers.get('origin')
            if origin and origin != f'{request.url.scheme}://{request.url.netloc}':
                return JSONResponse({'error': '僅允許同來源操作。'}, status_code=403)
            if user and not hmac.compare_digest(request.headers.get('x-csrf-token', ''), user['csrf']):
                return JSONResponse({'error': '請重新整理後再試。'}, status_code=403)
            if (path.startswith('/api/schedules') or path == '/api/workspace') and user and user['role'] != 'manager':
                return JSONResponse({'error': '需要排班管理者權限。'}, status_code=403)
        response = await call_next(request)
        if protected or path == '/login' or path.startswith('/api/auth'):
            response.headers['Cache-Control'] = 'no-store'
            response.headers['X-Frame-Options'] = 'DENY'
        return response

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
        token, status = await run_in_threadpool(auth.login, username, password, request.client.host)
        if status == 429:
            return JSONResponse({'error': f'嘗試次數過多，請 {token} 秒後再試。'}, status_code=429, headers={'Retry-After': str(token)})
        if status != 200:
            return JSONResponse({'error': '帳號或密碼不正確。'}, status_code=status)
        # 重新登入時撤銷原本工作階段。
        with auth.database() as db:
            db.execute('DELETE FROM sessions WHERE token_hash=?', (auth.digest(request.cookies.get(auth.COOKIE, '')),))
        response = JSONResponse({'status': 'ok'})
        response.set_cookie(auth.COOKIE, token, httponly=True, samesite='strict', secure=request.url.scheme == 'https', max_age=auth.SESSION_SECONDS)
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
