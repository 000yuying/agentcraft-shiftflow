"""SHIFT-S032 工時彙總與薪資預估；只讀取已保存的工作區與求解結果，不新增資料表。

尚未定案的勞動法規規則（加班、休息日、國定假日、休息時間、月薪換算、取整）一律不計算，
回應以 excluded 明列，避免把預估值誤當成正式薪資。
"""
import re
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from typing import Annotated
from pydantic import Field, StrictInt, StringConstraints
from .workspace import Record
from . import staff

# 與 frontend/schedule-model.js 的 shiftHours() 相同規則，兩邊對同一字串得到相同時數。
TIME = re.compile(r'^\s*(\d{2}):(\d{2})\s*[–-]\s*(\d{2}):(\d{2})\s*$')
EXCLUDED = ['加班費與加班時數判定', '休息日與國定假日出勤加給', '夜間時段', '休息時間扣除',
            '月薪換算時薪', '勞健保與所得稅', '金額取整至元']

Code = Annotated[str, StringConstraints(pattern=r'^E-[0-9]{3,6}$')]
# 上限只為阻擋明顯錯誤輸入，不代表任何法定或公司薪資規則。
Rate = Annotated[StrictInt, Field(ge=1, le=100000)]


class PayEstimateRequest(Record):
    hourly_rates: Annotated[dict[Code, Rate], Field(max_length=100)]


def shift_minutes(time):
    """可解析回傳分鐘數（結束早於開始視為跨日），自由文字回傳 None。"""
    match = TIME.match(time or '')
    if not match:
        return None
    h, m, eh, em = (int(v) for v in match.groups())
    if h > 23 or eh > 23 or m > 59 or em > 59:
        return None
    delta = eh * 60 + em - h * 60 - m
    return delta + 1440 if delta < 0 else delta


def hours(db):
    """在呼叫者 BEGIN IMMEDIATE 交易內彙總目前保存班表；跨日班整段計入開始日。"""
    data, result = staff.migrate(db)
    if data is None:
        return {'week_start': None, 'week_end': None, 'schedule_status': None, 'shift_types': [], 'items': [],
                'totals': {'worker_count': 0, 'shift_count': 0, 'scheduled_minutes': 0, 'unparsed_shift_count': 0},
                'complete': True, 'excluded': EXCLUDED}
    minutes = {t['name']: shift_minutes(t['time']) for t in data['types']}
    profiles = {r['code']: r for r in staff.records(db)}
    status = result['status'] if result else None
    assignments = result['assignments'] if status == 'feasible' else []
    shifts = {w['code']: [] for w in data['workers']}
    for a in sorted(assignments, key=lambda a: a['shift_id']):
        for code in a['worker_ids']:
            if code in shifts:
                name = a['shift_id'][11:]
                shifts[code].append({'date': a['date'], 'shift': name, 'minutes': minutes.get(name)})
    items = []
    for w in data['workers']:
        profile = profiles.get(w['code'], {})
        own = shifts[w['code']]
        total = sum(s['minutes'] for s in own if s['minutes'] is not None)
        unparsed = sum(1 for s in own if s['minutes'] is None)
        limit = profile.get('weekly_hours_limit')
        items.append({'code': w['code'], 'name': profile.get('name', w['name']),
                      'employment_type': profile.get('employment_type'), 'active': profile.get('active', True),
                      'shift_count': len(own), 'scheduled_minutes': total, 'unparsed_shift_count': unparsed,
                      'weekly_hours_limit': limit,
                      # 只和店長自行填寫的每週工時上限比較；不足以判斷時（含無法解析的班）回傳 null。
                      'exceeds_weekly_hours_limit': None if limit is None or (unparsed and total <= limit * 60) else total > limit * 60,
                      'shifts': own})
    unparsed_total = sum(i['unparsed_shift_count'] for i in items)
    return {'week_start': data['start'], 'week_end': (date.fromisoformat(data['start']) + timedelta(days=6)).isoformat(),
            'schedule_status': status,
            'shift_types': [{'name': t['name'], 'time': t['time'], 'minutes': minutes[t['name']]} for t in data['types']],
            'items': items,
            'totals': {'worker_count': len(items), 'shift_count': sum(i['shift_count'] for i in items),
                       'scheduled_minutes': sum(i['scheduled_minutes'] for i in items), 'unparsed_shift_count': unparsed_total},
            'complete': unparsed_total == 0, 'excluded': EXCLUDED}


def money(value):
    return str(value.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP))


def pay_estimate(db, value):
    """以呼叫者提供的時薪 × 排定工時估算基本薪資；不保存時薪，也不套用任何加給倍率。"""
    report = hours(db)
    known = {i['code'] for i in report['items']}
    if not value.hourly_rates.keys() <= known:
        raise ValueError('時薪對應的員工不在目前班表')
    items, total = [], Decimal(0)
    for i in report['items']:
        rate = value.hourly_rates.get(i['code'])
        pay = None
        if rate is not None and not i['unparsed_shift_count']:
            pay = Decimal(i['scheduled_minutes'] * rate) / 60
            total += pay.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
        items.append({'code': i['code'], 'name': i['name'], 'scheduled_minutes': i['scheduled_minutes'],
                      'unparsed_shift_count': i['unparsed_shift_count'], 'hourly_rate': rate,
                      'base_pay': money(pay) if pay is not None else None})
    missing = [i['code'] for i in items if i['hourly_rate'] is None]
    return {'week_start': report['week_start'], 'week_end': report['week_end'], 'schedule_status': report['schedule_status'],
            'items': items, 'total_base_pay': money(total), 'missing_rates': missing,
            'complete': report['complete'] and not missing, 'excluded': EXCLUDED}
