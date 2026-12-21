"""逐週報班資料；截止檢查與覆蓋在同一 SQLite 寫入交易內。"""
import json
from datetime import date, datetime, timedelta, timezone
from typing import Annotated, Literal
from pydantic import AwareDatetime, Field, field_validator, model_validator
from .workspace import Record
from . import staff


class AvailabilityWindow(Record):
    deadline: AwareDatetime

    @field_validator('deadline', mode='before')
    @classmethod
    def explicit_timezone(cls, value):
        if not isinstance(value, str) or datetime.fromisoformat(value).utcoffset() is None:
            raise ValueError('截止時間須為含時區的 ISO 時間字串')
        return value


class AvailabilitySlot(Record):
    date: date
    period: Literal['early', 'mid', 'late']

    @field_validator('date', mode='before')
    @classmethod
    def calendar_date(cls, value):
        if not isinstance(value, str) or date.fromisoformat(value).isoformat() != value:
            raise ValueError('日期須為 YYYY-MM-DD')
        return value


class AvailabilityWrite(Record):
    slots: Annotated[list[AvailabilitySlot], Field(max_length=21)]

    @model_validator(mode='after')
    def unique(self):
        if len({(s.date, s.period) for s in self.slots}) != len(self.slots):
            raise ValueError('時段不可重複')
        return self


def now():
    return datetime.now(timezone.utc)


def validate_week(week):
    # 明確指定七日區間；不推測週起始星期或依主機時間決定目標週。
    week + timedelta(days=6)
    return week.isoformat()


def own_code(db, username):
    staff.migrate(db)
    matches = [w['code'] for w in staff.records(db) if w['account_username'] == username]
    if len(matches) != 1:
        raise PermissionError('帳號尚未明確連結員工。')
    return matches[0]


def window(db, week):
    row = db.execute('SELECT deadline FROM availability_windows WHERE week_start=?', (validate_week(week),)).fetchone()
    deadline = row['deadline'] if row else None
    return {'week_start': week.isoformat(), 'deadline': deadline,
            'open': deadline is not None and now() < datetime.fromisoformat(deadline)}


def current_window(db):
    instant = now()
    rows = db.execute('SELECT week_start, deadline FROM availability_windows').fetchall()
    opened = [(datetime.fromisoformat(row['deadline']), row['week_start'], row['deadline'])
              for row in rows if instant < datetime.fromisoformat(row['deadline'])]
    if not opened:
        return {'week_start': None, 'deadline': None, 'open': False}
    # ISO 字串的時差可能不同，須以實際時間排序；同時截止以週起點穩定排序。
    _, week, deadline = min(opened)
    return {'week_start': week, 'deadline': deadline, 'open': True}


def configure(db, week, value):
    key = validate_week(week)
    db.execute('INSERT INTO availability_windows VALUES (?,?) ON CONFLICT(week_start) DO UPDATE SET deadline=excluded.deadline',
               (key, value.deadline.isoformat()))
    return window(db, week)


def read(db, week, code):
    row = db.execute('SELECT slots FROM availabilities WHERE week_start=? AND code=?', (validate_week(week), code)).fetchone()
    return {'code': code, 'submitted': row is not None, 'slots': json.loads(row['slots']) if row else []}


def save(db, week, code, value):
    key = validate_week(week)
    if any(not week <= s.date <= week + timedelta(days=6) for s in value.slots):
        raise ValueError('日期須位於目標週')
    if not window(db, week)['open']:
        raise PermissionError('尚未開放報班或已截止。')
    slots = sorted((s.model_dump(mode='json') for s in value.slots), key=lambda s: (s['date'], s['period']))
    encoded = json.dumps(slots)
    db.execute('''INSERT INTO availabilities VALUES (?,?,?) ON CONFLICT(week_start,code)
                  DO UPDATE SET slots=excluded.slots WHERE availabilities.slots<>excluded.slots''', (key, code, encoded))
    return {**window(db, week), **read(db, week, code)}
