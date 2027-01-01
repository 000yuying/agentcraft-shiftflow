"""兩班間隔不足 11 小時警示（SHIFT-S046）。

白話說明：依班表登記的班別起訖時間，算出同一位員工「前一班結束到下一班開始」隔多久；
不足 11 小時就列出來提醒。班表的 date 是開始日，跨日班的結束時間算到隔天。
只警示、唯讀：不擋發布、不改求解器，也不代表班表已符合勞動法規。
上一週的資料取自起始日剛好早 7 天那一週的最新發布版；沒有就標示未檢查。
"""
import json
import re
from datetime import date, datetime, timedelta
from . import publications, staff

# 門檻取自設計稿 SFRules（兩班間隔 ≥ 11 小時）；剛好 11 小時不警示。
REQUIRED_MINUTES = 11 * 60
LEVELS = ('ok', 'incomplete', 'warn')
# 與 frontend/schedule-model.js 的 shiftHours 接受相同寫法。
TIME = re.compile(r'\s*([0-9]{2}):([0-9]{2})\s*[–-]\s*([0-9]{2}):([0-9]{2})\s*')
NOT_DEFINED = '找不到班別時段設定'
BAD_FORMAT = '班別時間格式無法解析（需為 HH:MM–HH:MM）'
SAME_TIME = '開始與結束時間相同，無法判斷班別長度'
LIMITATIONS = ['只依班表登記的班別起訖時間計算，未納入實際打卡、加班與臨時換班。',
               '未處理法規例外（例如經同意縮短間隔），請人工確認。',
               '僅供警示，不會擋下發布，也不代表班表已符合勞動法規。']


def span(day, time):
    """回傳 (開始, 結束, None)；無法判斷時回傳 (None, None, 原因)。"""
    if time is None:
        return None, None, NOT_DEFINED
    match = TIME.fullmatch(time)
    if not match:
        return None, None, BAD_FORMAT
    hour, minute, end_hour, end_minute = map(int, match.groups())
    if max(hour, end_hour) > 23 or max(minute, end_minute) > 59:
        return None, None, BAD_FORMAT
    begin, finish = hour * 60 + minute, end_hour * 60 + end_minute
    if begin == finish:
        return None, None, SAME_TIME
    midnight = datetime.combine(date.fromisoformat(day), datetime.min.time())
    start = midnight + timedelta(minutes=begin)
    end = midnight + timedelta(minutes=finish + (1440 if finish < begin else 0))
    return start, end, None


def check_worker(shifts):
    """shifts: [{date, type, time, week}]；回傳（間隔不足清單, 無法檢查清單, 本週最短間隔分鐘或 None）。"""
    timed, unchecked = [], []
    for shift in shifts:
        start, end, reason = span(shift['date'], shift['time'])
        if reason:
            unchecked.append({**shift, 'reason': reason})
        else:
            timed.append({**shift, 'start': start, 'end': end})
    violations, latest, shortest = [], None, None
    for shift in sorted(timed, key=lambda s: (s['start'], s['end'])):
        # 和「目前最晚下班的那一班」比較，避免長班包住短班時漏算。
        if latest and shift['week'] == 'current':
            rest = int((shift['start'] - latest['end']).total_seconds() // 60)
            shortest = max(rest, 0) if shortest is None else min(shortest, max(rest, 0))
            if rest < REQUIRED_MINUTES:
                violations.append({'previous': present(latest), 'next': present(shift),
                                   'rest_minutes': max(rest, 0),
                                   'shortfall_minutes': REQUIRED_MINUTES - max(rest, 0),
                                   'overlap': rest < 0})
        if not latest or shift['end'] > latest['end']:
            latest = shift
    return violations, sorted(unchecked, key=lambda s: (s['date'], s['type'])), shortest


def present(shift):
    return {**shift, 'start': shift['start'].isoformat(timespec='minutes'),
            'end': shift['end'].isoformat(timespec='minutes')}


def collect(assignments, types, week, into):
    """把指派結果依員工整理成班次清單。"""
    times = {t['name']: t['time'] for t in types}
    for assignment in assignments:
        day, shift_id = assignment['date'], assignment['shift_id']
        name = shift_id.removeprefix(f'{day}_')
        for code in assignment['worker_ids']:
            into.setdefault(code, []).append({'date': day, 'type': name, 'time': times.get(name), 'week': week})


def previous_publication(db, week):
    """起始日剛好早 7 天那一週的最新發布版；沒有則回傳 None。"""
    previous = week - timedelta(days=7)
    version = publications.latest_version(db, previous)
    return publications.publication(db, previous, version) if version else None


def collect_previous(published, week, into):
    """把上一週發布版靠近本週的班次併入清單。"""
    snapshot, earlier = published['snapshot'], {}
    collect(snapshot['result']['assignments'], snapshot['types'], 'previous', earlier)
    for code, shifts in earlier.items():
        # 更早的班次最晚也在本週開始前一天以上就結束，不影響本週交界。
        near = [s for s in shifts if s['date'] >= (week - timedelta(days=2)).isoformat()]
        into.setdefault(code, []).extend(near)


def report(db):
    """讀取目前工作區班表與上一週發布版；沒有工作區或可行班表時丟 LookupError。"""
    data, result = staff.migrate(db)
    if data is None:
        raise LookupError('尚未建立工作區。')
    if not result or result.get('status') != 'feasible':
        raise LookupError('尚未產生可行班表。')
    week = date.fromisoformat(data['start'])
    worked = {}
    collect(result.get('assignments', []), data['types'], 'current', worked)
    published = previous_publication(db, week)
    if published:
        collect_previous(published, week, worked)
    people = {w['code']: w for w in staff.records(db)}
    items = []
    for worker in data['workers']:
        person = people.get(worker['code'], worker)
        if person.get('active') is False:
            continue
        violations, unchecked, shortest = check_worker(worked.get(worker['code'], []))
        level = 'warn' if violations else 'incomplete' if unchecked else 'ok'
        items.append({'code': worker['code'], 'name': person['name'], 'level': level,
                      'min_rest_minutes': shortest, 'violations': violations, 'unchecked_shifts': unchecked})
    previous = {'week_start': (week - timedelta(days=7)).isoformat(),
                'version': published['version'] if published else None}
    ranges = []
    if not published:
        previous['status'] = 'not_checked'
        ranges.append({'boundary': 'previous', 'reason': '沒有上一週的發布版班表，未檢查上一週最後班次到本週的間隔。'})
    elif any(s['week'] == 'previous' for i in items for s in i['unchecked_shifts']):
        previous['status'] = 'partial'
        ranges.append({'boundary': 'previous', 'reason': '上一週交界有班別缺少可辨識的時間，僅部分檢查。'})
    else:
        previous['status'] = 'checked'
    ranges.append({'boundary': 'next', 'reason': '未檢查本週最後班次到下一週的間隔。'})
    return {'week_start': data['start'], 'required_minutes': REQUIRED_MINUTES,
            'status': max((i['level'] for i in items), key=LEVELS.index, default='ok'), 'can_publish': True,
            'counts': {level: sum(i['level'] == level for i in items) for level in LEVELS},
            'previous_week': previous, 'unchecked_ranges': ranges, 'limitations': LIMITATIONS, 'items': items}
