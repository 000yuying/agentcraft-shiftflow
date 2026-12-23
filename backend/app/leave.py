"""員工報假資料：建立、查詢、撤回與附件；全在同一 SQLite 寫入交易內。"""
from datetime import date, datetime, timezone
from typing import Annotated, Literal
from pydantic import Field, StringConstraints, field_validator
from .workspace import Record

KINDS = ('特休', '事假', '病假', '公假', '喪假')
SPANS = ('full', 'am', 'pm')
ACTIVE = ('pending', 'approved')
MAX_ATTACHMENT = 5 * 1024 * 1024
MAX_ATTACHMENTS = 5
MAX_PAGE = 500  # 單頁筆數上限，也是未指定 limit 時的預設值
# 只收圖片與 PDF；以檔頭比對，不信任使用者宣稱的類型。
SIGNATURES = {'image/jpeg': b'\xff\xd8\xff', 'image/png': b'\x89PNG\r\n\x1a\n', 'application/pdf': b'%PDF-'}


class LeaveNotFound(LookupError):
    pass


class LeaveConflict(Exception):
    pass


class LeaveWrite(Record):
    kind: Literal['特休', '事假', '病假', '公假', '喪假']
    date: date
    span: Literal['full', 'am', 'pm'] = 'full'
    reason: Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)] = ''

    @field_validator('date', mode='before')
    @classmethod
    def calendar_date(cls, value):
        if not isinstance(value, str) or date.fromisoformat(value).isoformat() != value or not '2000' <= value[:4] <= '2099':
            raise ValueError('日期須為 YYYY-MM-DD 且介於 2000 至 2099 年')
        return value


def now():
    return datetime.now(timezone.utc)


def attachments(db, request_id):
    return [dict(r) for r in db.execute(
        'SELECT id, filename, content_type, size, created_at FROM leave_attachments WHERE request_id=? ORDER BY id', (request_id,))]


def present(db, row):
    return {**{k: row[k] for k in ('id', 'code', 'kind', 'date', 'span', 'reason', 'status', 'created_at', 'withdrawn_at')},
            'attachments': attachments(db, row['id'])}


def fetch(db, request_id):
    row = db.execute('SELECT * FROM leave_requests WHERE id=?', (request_id,)).fetchone()
    if not row:
        raise LeaveNotFound()
    return row


def create(db, code, value):
    day = value.date.isoformat()
    clash = db.execute(f"SELECT span FROM leave_requests WHERE code=? AND date=? AND status IN ({','.join('?' * len(ACTIVE))})",
                       (code, day, *ACTIVE)).fetchall()
    if any('full' in (r['span'], value.span) or r['span'] == value.span for r in clash):
        raise LeaveConflict('同一天同時段已有進行中的請假申請。')
    stamp = now().isoformat()
    cursor = db.execute('INSERT INTO leave_requests (code, kind, date, span, reason, status, created_at) VALUES (?,?,?,?,?,?,?)',
                        (code, value.kind, day, value.span, value.reason, 'pending', stamp))
    return present(db, fetch(db, cursor.lastrowid))


def listing(db, code=None, status=None, date_from=None, date_to=None, limit=MAX_PAGE, offset=0):
    """一頁申請與符合條件的完整筆數；同日再依編號排序，翻頁順序固定。"""
    clauses, params = [], []
    for sql, item in (('code=?', code), ('status=?', status), ('date>=?', date_from), ('date<=?', date_to)):
        if item:
            clauses.append(sql)
            params.append(item)
    where = ' WHERE ' + ' AND '.join(clauses) if clauses else ''
    rows = db.execute(f'SELECT * FROM leave_requests{where} ORDER BY date DESC, id DESC LIMIT ? OFFSET ?', (*params, limit, offset)).fetchall()
    total = db.execute(f'SELECT count(*) FROM leave_requests{where}', params).fetchone()[0]
    return {'items': [present(db, r) for r in rows], 'total': total}


def withdraw(db, request_id):
    row = fetch(db, request_id)
    if row['status'] == 'withdrawn':
        return present(db, row)  # 重送不改變撤回時間
    if row['status'] != 'pending':
        raise LeaveConflict('只有待審的請假申請可以撤回。')
    db.execute("UPDATE leave_requests SET status='withdrawn', withdrawn_at=? WHERE id=?", (now().isoformat(), request_id))
    return present(db, fetch(db, request_id))


def add_attachment(db, request_id, filename, content_type, data):
    row = fetch(db, request_id)
    if row['status'] != 'pending':
        raise LeaveConflict('只有待審的請假申請可以補附件。')
    if not data:
        raise ValueError('附件不可為空。')
    if content_type not in SIGNATURES or not data.startswith(SIGNATURES[content_type]):
        raise TypeError('附件僅限 JPEG、PNG 或 PDF，且內容須與類型相符。')
    if db.execute('SELECT count(*) FROM leave_attachments WHERE request_id=?', (request_id,)).fetchone()[0] >= MAX_ATTACHMENTS:
        raise LeaveConflict(f'每筆申請最多 {MAX_ATTACHMENTS} 個附件。')
    db.execute('INSERT INTO leave_attachments (request_id, filename, content_type, size, data, created_at) VALUES (?,?,?,?,?,?)',
               (request_id, filename, content_type, len(data), data, now().isoformat()))
    return present(db, row)


def read_attachment(db, request_id, attachment_id):
    row = db.execute('SELECT filename, content_type, data FROM leave_attachments WHERE request_id=? AND id=?',
                     (request_id, attachment_id)).fetchone()
    if not row:
        raise LeaveNotFound()
    return row
