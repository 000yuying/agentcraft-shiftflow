"""七休一與連續上班天數檢查（SHIFT-S044）。

白話說明：勞基法要求每 7 天至少 1 天例假。這裡只看已保存班表中，
每位員工在目標週內「連續有排班的天數」：連續 6 天提醒、連續 7 天擋發布。
跨日夜班依設計稿 SF-13 算在開始那一天（班表的 date 即開始日）。
本檢查唯讀，不寫入任何資料；尚無上週資料，所以不跨週累計（見 open_start／open_end）。
"""
from datetime import date, timedelta
from . import staff

# 門檻取自設計稿 SFRules（連續 6 天黃色提醒、7 天紅色擋發布）；是否調整屬產品決定。
WARN_DAYS = 6
BLOCK_DAYS = 7
LEVELS = ('ok', 'warn', 'block')


def level_of(days):
    return 'block' if days >= BLOCK_DAYS else 'warn' if days >= WARN_DAYS else 'ok'


def worst(levels):
    return max(levels, key=LEVELS.index, default='ok')


def dates_of(shifts):
    """班次清單轉成有排班的日期集合。"""
    return {date.fromisoformat(s['date']) for s in shifts}


def check_worker(week, worked):
    """worked 為該員工有排班的日期集合；回傳逐日連續天數與連續區間。"""
    days, runs, run = [], [], 0
    for i in range(7):
        day = week + timedelta(days=i)
        run = run + 1 if day in worked else 0
        days.append({'date': day.isoformat(), 'working': day in worked, 'run': run})
        last = i == 6 or (week + timedelta(days=i + 1)) not in worked
        if run and last:
            runs.append({'start_date': (day - timedelta(days=run - 1)).isoformat(), 'end_date': day.isoformat(),
                         'length': run, 'level': level_of(run),
                         'open_start': run == i + 1, 'open_end': i == 6})
    return days, runs


def report(db):
    """讀取目前工作區與已保存班表；沒有工作區或沒有可行班表時丟 LookupError。"""
    data, result = staff.migrate(db)
    if data is None:
        raise LookupError('尚未建立工作區。')
    if not result or result.get('status') != 'feasible':
        raise LookupError('尚未產生可行班表。')
    week = date.fromisoformat(data['start'])
    people = {w['code']: w for w in staff.records(db)}
    worked = {}
    for assignment in result.get('assignments', []):
        for code in assignment['worker_ids']:
            worked.setdefault(code, set()).add(date.fromisoformat(assignment['date']))
    items = []
    for worker in data['workers']:
        person = people.get(worker['code'], worker)
        if person.get('active') is False:
            continue
        days, runs = check_worker(week, worked.get(worker['code'], set()))
        max_run = max((d['run'] for d in days), default=0)
        items.append({'code': worker['code'], 'name': person['name'], 'level': level_of(max_run),
                      'max_run': max_run, 'work_days': sum(d['working'] for d in days),
                      'days': days, 'runs': [r for r in runs if r['level'] != 'ok']})
    status = worst(i['level'] for i in items)
    return {'week_start': data['start'], 'warn_days': WARN_DAYS, 'block_days': BLOCK_DAYS,
            'status': status, 'can_publish': status != 'block',
            'counts': {level: sum(i['level'] == level for i in items) for level in LEVELS},
            'items': items}
