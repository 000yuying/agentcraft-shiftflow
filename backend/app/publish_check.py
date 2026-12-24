"""發布前檢查清單（SHIFT-S050）：把既有規則彙整成一份結果，發布時由伺服器重算把關。

等級說明：ok 通過；warn 建議確認（店長確認後才能發布）；block 必須修正（不能發布）。
只讀取發布候選快照、員工、請假與上一週發布版，不寫入資料，也不代表班表已符合勞動法規。
"""
import hashlib
import json
from datetime import timedelta
from . import rest_interval, rest_rules

LEVELS = ('ok', 'warn', 'block')
SPANS = {'full': '全天', 'am': '上午', 'pm': '下午'}
WEEKDAYS = '一二三四五六日'
# 尚無可靠資料來源的規則要明講，避免店長誤以為已經檢查。
NOT_CHECKED = ['每月加班時數上限', '例假、休息日與國定假日', '跨週的連續上班天數', '本週最後一班到下一週的間隔']


def day_label(day):
    return f'{day.month}/{day.day}（{WEEKDAYS[day.weekday()]}）'


def person(names, code):
    return f'{names.get(code, code)} {code}'


def item(rule, level, title, detail, code=None, dates=()):
    return {'id': ':'.join([rule, code or 'all', *dates]), 'rule': rule, 'level': level, 'title': title,
            'detail': detail, 'worker_code': code, 'dates': list(dates)}


def rest_day_items(week, worked, names):
    found = []
    for code in names:
        _, runs = rest_rules.check_worker(week, worked.get(code, set()))
        for run in (r for r in runs if r['level'] != 'ok'):
            days = [d for d in (week + timedelta(days=i) for i in range(7))
                    if run['start_date'] <= d.isoformat() <= run['end_date']]
            detail = ('每 7 天至少要有 1 天例假。請到員工頁調低每週班數，再重新產生班表。' if run['level'] == 'block'
                      else '已接近上限，請確認前後週有排休。')
            found.append(item('rest_day', run['level'], f"連續上班 {run['length']} 天：{person(names, code)}",
                              f'{day_label(days[0])}到{day_label(days[-1])}都有班。{detail}', code, [d.isoformat() for d in days]))
    return found or [item('rest_day', 'ok', '沒有人連續上班 6 天以上', '只計算本週，上一週的連續天數不會累計。')]


def interval_items(shifts, names, previous_known):
    found = []
    for code in names:
        violations, unchecked, _ = rest_interval.check_worker(shifts.get(code, []))
        for v in violations:
            hours, minutes = divmod(v['rest_minutes'], 60)
            gap = '兩班時間重疊' if v['overlap'] else f"只隔 {hours} 小時{f' {minutes} 分' if minutes else ''}"
            before, after = v['previous'], v['next']
            detail = (f"{before['start'][5:10].replace('-', '/')} {before['type']} {before['end'][11:]} 下班，"
                      f"{after['start'][5:10].replace('-', '/')} {after['type']} {after['start'][11:]} 上班，{gap}。")
            dates = [s['date'] for s in (before, after) if s['week'] == 'current']
            found.append(item('rest_interval', 'warn', f'間隔不足 11 小時：{person(names, code)}', detail, code, dates))
        current = [s for s in unchecked if s['week'] == 'current']
        if current:
            found.append(item('rest_interval_unknown', 'warn', f'無法檢查班次間隔：{person(names, code)}',
                              f"{len(current)} 個班次沒有可辨識的起訖時間，請自行確認休息時間。", code, [s['date'] for s in current]))
    return found or [item('rest_interval', 'ok', '兩班間隔都有 11 小時以上',
                          '已包含上一週發布的最後班次。' if previous_known else '上一週沒有發布班表，未檢查跨週的間隔。')]


def leave_items(db, week, worked, names):
    rows = db.execute("SELECT code,kind,date,span,status FROM leave_requests WHERE status IN ('pending','approved') AND date BETWEEN ? AND ? ORDER BY date,id",
                      (week.isoformat(), (week + timedelta(days=6)).isoformat())).fetchall()
    found, clear = [], 0
    for row in rows:
        days = {d.isoformat(): d for d in worked.get(row['code'], set())}
        if row['date'] not in days:
            clear += row['status'] == 'approved'
            continue
        approved = row['status'] == 'approved'
        # 半天假與班別時段無法可靠對應，只提醒，不擋發布。
        level = 'block' if approved and row['span'] == 'full' else 'warn'
        state = '已核准' if approved else '待審'
        found.append(item(f"leave_{row['span']}", level, f"請假當天有排班：{person(names, row['code'])}",
                          f"{day_label(days[row['date']])}{SPANS[row['span']]}{row['kind']}（{state}），但當天已排班。", row['code'], [row['date']]))
    detail = f'本週 {clear} 筆已核准請假，當天都沒有排班。' if clear else '本週沒有和請假衝突的班次。'
    return found or [item('leave', 'ok', '請假都已排開', detail)]


def name_items(names):
    groups = {}
    for code, name in names.items():
        groups.setdefault(name, []).append(code)
    same = [f"{name}：{'、'.join(codes)}" for name, codes in groups.items() if len(codes) > 1]
    if not same:
        return []
    return [item('same_name', 'ok', '同名員工已用編號區分', '；'.join(same) + '。')]


def build(db, week, snapshot):
    """依發布候選快照產生檢查結果；confirm_token 綁定需確認的內容，內容一變就要重新確認。"""
    names = {w['code']: w['name'] for w in snapshot['workers']}
    assignments = snapshot['result']['assignments']
    shifts = {}
    rest_interval.collect(assignments, snapshot['types'], 'current', shifts)
    worked = {code: rest_rules.dates_of(rows) for code, rows in shifts.items()}
    published = rest_interval.previous_publication(db, week)
    if published:
        rest_interval.collect_previous(published, week, shifts)
    people = sum(len(a['worker_ids']) for a in assignments)
    total = sum(1 for a in assignments if a['worker_ids'])
    items = [item('coverage', 'ok', '所有班次已排滿', f'{total} 個班次、{people} 人次都已安排。')]
    items += rest_day_items(week, worked, names) + interval_items(shifts, names, bool(published))
    items += leave_items(db, week, worked, names) + name_items(names)
    warnings = [i for i in items if i['level'] == 'warn']
    token = hashlib.sha256(json.dumps(warnings, ensure_ascii=False, sort_keys=True).encode()).hexdigest() if warnings else None
    return {'status': max((i['level'] for i in items), key=LEVELS.index), 'can_publish': not any(i['level'] == 'block' for i in items),
            'counts': {level: sum(i['level'] == level for i in items) for level in LEVELS},
            'confirm_token': token, 'items': items, 'not_checked': NOT_CHECKED}
