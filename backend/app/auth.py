"""本機帳號與工作階段；只依賴標準函式庫。"""
import hashlib
import hmac
import math
import json
import os
from pathlib import Path
import secrets
import sqlite3
import time
from contextlib import contextmanager

COOKIE = 'shiftflow_session'
SESSION_SECONDS = 8 * 60 * 60


@contextmanager
def database():
    path = Path(os.environ.get('SHIFTFLOW_AUTH_DB', Path(__file__).resolve().parents[1] / 'local-data/auth.sqlite3'))
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    connection = sqlite3.connect(path, timeout=10)
    os.chmod(path, 0o600)
    connection.row_factory = sqlite3.Row
    try:
        connection.executescript('''
        CREATE TABLE IF NOT EXISTS users (username TEXT PRIMARY KEY, role TEXT NOT NULL, salt TEXT NOT NULL, password_hash TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS sessions (token_hash TEXT PRIMARY KEY, username TEXT NOT NULL, csrf TEXT NOT NULL, expires REAL NOT NULL);
        CREATE TABLE IF NOT EXISTS attempts (key TEXT PRIMARY KEY, failures INTEGER NOT NULL, until REAL NOT NULL);
        CREATE TABLE IF NOT EXISTS workspace (id INTEGER PRIMARY KEY CHECK(id=1), data TEXT NOT NULL, result TEXT);
        CREATE TABLE IF NOT EXISTS staff (code TEXT PRIMARY KEY, data TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS staff_history (id INTEGER PRIMARY KEY AUTOINCREMENT, code TEXT NOT NULL, at TEXT NOT NULL, actor TEXT NOT NULL, fields TEXT NOT NULL, changes TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS availability_windows (week_start TEXT PRIMARY KEY, deadline TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS availabilities (week_start TEXT NOT NULL, code TEXT NOT NULL, slots TEXT NOT NULL, PRIMARY KEY(week_start,code));
        CREATE TABLE IF NOT EXISTS leave_requests (id INTEGER PRIMARY KEY AUTOINCREMENT, code TEXT NOT NULL, kind TEXT NOT NULL, date TEXT NOT NULL, span TEXT NOT NULL, reason TEXT NOT NULL, status TEXT NOT NULL, created_at TEXT NOT NULL, withdrawn_at TEXT);
        CREATE INDEX IF NOT EXISTS leave_requests_code_date ON leave_requests (code, date);
        CREATE TABLE IF NOT EXISTS leave_attachments (id INTEGER PRIMARY KEY AUTOINCREMENT, request_id INTEGER NOT NULL REFERENCES leave_requests(id), filename TEXT NOT NULL, content_type TEXT NOT NULL, size INTEGER NOT NULL, data BLOB NOT NULL, created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS punches (id INTEGER PRIMARY KEY AUTOINCREMENT, code TEXT NOT NULL, kind TEXT NOT NULL CHECK(kind IN ('in','out')),
            punched_at TEXT NOT NULL, received_at TEXT NOT NULL, shift_date TEXT, shift_type TEXT, shift_start TEXT, shift_end TEXT, pair_id INTEGER);
        CREATE INDEX IF NOT EXISTS punches_code_time ON punches(code, punched_at);
        CREATE UNIQUE INDEX IF NOT EXISTS punches_one_out_per_in ON punches(pair_id) WHERE pair_id IS NOT NULL;
        CREATE TABLE IF NOT EXISTS punch_requests (code TEXT NOT NULL, request_key TEXT NOT NULL, kind TEXT NOT NULL, client_time TEXT, punch_id INTEGER NOT NULL UNIQUE, PRIMARY KEY(code,request_key));
        CREATE TABLE IF NOT EXISTS schedules (id INTEGER PRIMARY KEY CHECK(id=1), payload TEXT NOT NULL, result TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS publications (id INTEGER PRIMARY KEY AUTOINCREMENT, week_start TEXT NOT NULL, version INTEGER NOT NULL CHECK(version>0), revision TEXT NOT NULL, snapshot TEXT NOT NULL, published_at TEXT NOT NULL, actor TEXT NOT NULL, UNIQUE(week_start,version));
        CREATE TABLE IF NOT EXISTS publication_recipients (id INTEGER PRIMARY KEY AUTOINCREMENT, publication_id INTEGER NOT NULL, code TEXT NOT NULL, username TEXT, status TEXT NOT NULL CHECK(status IN ('recorded','unavailable')), read_at TEXT, UNIQUE(publication_id,code));
        CREATE INDEX IF NOT EXISTS publication_inbox ON publication_recipients(username,code,id);
        ''')
        yield connection
        connection.commit()
    finally:
        connection.close()


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def password_hash(password, salt):
    return hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=16384, r=8, p=1).hex()


def create_user(username, role, password):
    username = username.strip().casefold()
    if not username or len(username) > 254 or role not in ('manager', 'viewer'):
        raise ValueError('帳號或角色不正確。')
    if len(password) < 12 or len(password) > 1024:
        raise ValueError('密碼須為 12 至 1024 字元。')
    salt = secrets.token_hex(16)
    hashed = password_hash(password, salt)
    try:
        with database() as db:
            db.execute('INSERT INTO users VALUES (?, ?, ?, ?)', (username, role, salt, hashed))
    except sqlite3.IntegrityError:
        raise ValueError('帳號已存在。') from None


def login(username, password, ip):
    username = username.strip().casefold()
    # 使用版本前綴，避免沿用舊的跨帳號 IP 鎖定紀錄。
    keys = ('pair:' + digest(json.dumps([username, ip])), 'ip-window:' + digest(ip))
    now = time.time()
    with database() as db:
        db.execute('BEGIN IMMEDIATE')
        wait = 0
        for key, limit in zip(keys, (5, 20)):
            row = db.execute('SELECT * FROM attempts WHERE key=?', (key,)).fetchone()
            if row and row['failures'] >= limit and row['until'] > now:
                wait = max(wait, math.ceil(row['until'] - now))
        if wait:
            # 429 的第一個回傳值是剩餘秒數；不寫入失敗紀錄。
            return wait, 429
        user = db.execute('SELECT * FROM users WHERE username=?', (username,)).fetchone()
        salt = user['salt'] if user else '00' * 16
        hashed = password_hash(password, salt)
        disabled = db.execute("SELECT 1 FROM staff WHERE json_extract(data, '$.account_username')=? AND json_extract(data, '$.account_status')='disabled'", (username,)).fetchone()
        if not user or disabled or not hmac.compare_digest(hashed, user['password_hash']):
            for key in keys:
                db.execute('''INSERT INTO attempts VALUES (?,1,?) ON CONFLICT(key) DO UPDATE SET
                failures=CASE WHEN until <= ? THEN 1 ELSE failures+1 END,
                until=CASE WHEN until <= ? THEN excluded.until ELSE until END''', (key, now + 60, now, now))
            return None, 401
        db.execute('DELETE FROM attempts WHERE key=?', (keys[0],))
        token, csrf = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
        db.execute('DELETE FROM sessions WHERE expires <= ?', (now,))
        db.execute('INSERT INTO sessions VALUES (?,?,?,?)', (digest(token), username, csrf, now + SESSION_SECONDS))
        from datetime import datetime, timezone
        db.execute("UPDATE staff SET data=json_set(data, '$.last_login_at', ?) WHERE json_extract(data, '$.account_username')=?",
                   (datetime.now(timezone.utc).isoformat(), username))
        return token, 200


def session(token):
    with database() as db:
        return db.execute('''SELECT users.username, users.role, sessions.csrf FROM sessions
        JOIN users USING(username) WHERE token_hash=? AND expires>?
        AND NOT EXISTS (SELECT 1 FROM staff WHERE json_extract(data, '$.account_username')=users.username
                        AND json_extract(data, '$.account_status')='disabled')''', (digest(token), time.time())).fetchone()
