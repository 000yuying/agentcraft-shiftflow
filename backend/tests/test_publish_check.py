"""SHIFT-S050：發布前檢查彙總、伺服器把關與求解避讓。"""
import json
from datetime import date
from pathlib import Path
import pytest
from app import auth, demo, publish_check, rest_interval, rest_rules, staff
from app.scheduling import short_rest_pairs, solve_schedule
from app.workspace import Workspace
from test_auth import signed

WEEK = '2026-12-07'
BASE = '/api/publications/' + WEEK
DAYS = [f'2026-12-{d:02d}' for d in range(7, 14)]
TYPES = [{'name': '早班', 'time': '07:00–15:00', 'color': 'amber'}, {'name': '晚班', 'time': '15:00–23:00', 'color': 'mid'}]


def save(manager, plan, names=('林沐晴', '陳星禾'), types=TYPES, start=WEEK):
    """plan：{日期: {班別: [員工順序]}}；直接保存指定班表，不依賴求解器選擇。"""
    workers = [{'name': n, 'max': 7, 'types': [t['name'] for t in types], 'days': list(range(7))} for n in names]
    demand = {f'{day}_{kind}': len(who) for day, kinds in plan.items() for kind, who in kinds.items()}
    data = {'start': start, 'workers': workers, 'types': types, 'demand': demand}
    current = manager.get('/api/workspace?identity=code').json()['workspace']
    if current:
        for worker, old in zip(workers, current['workers']):
            worker['code'] = old['code']
    response = manager.put('/api/workspace?identity=code', json={'workspace': data})
    assert response.status_code == 200, response.text
    saved = response.json()['workspace']
    codes = [w['code'] for w in saved['workers']]
    shifts = Workspace.model_validate(saved).payload()['shifts']
    result = {'status': 'feasible', 'message': '', 'assignments': [
        {'shift_id': s['id'], 'date': s['date'],
         'worker_ids': [codes[i] for i in plan.get(s['date'], {}).get(s['id'][11:], [])]} for s in shifts]}
    with auth.database() as db:
        staff.save_workspace(db, saved, result)
    return codes


def draft(manager, base=BASE):
    response = manager.get(base + '/draft?source=workspace')
    assert response.status_code == 200, response.text
    return response.json()


def body(value, **extra):
    return {'source': 'workspace', 'revision': value['revision'], 'expected_version': value['latest_version'], **extra}


def levels(value):
    return {i['rule']: i['level'] for i in value['check']['items']}


def test_clean_schedule_needs_no_confirmation():
    manager = signed()
    save(manager, {d: {'早班': [0]} for d in DAYS[:5]})
    value = draft(manager)
    assert value['check']['status'] == 'ok' and value['check']['confirm_token'] is None
    assert levels(value) == {'coverage': 'ok', 'rest_day': 'ok', 'rest_interval': 'ok', 'leave': 'ok'}
    assert '每月加班時數上限' in value['check']['not_checked']
    assert manager.post(BASE, json=body(value)).status_code == 200


def test_seven_days_blocks_and_six_days_needs_confirmation():
    manager = signed()
    codes = save(manager, {d: {'早班': [0]} for d in DAYS})
    value = draft(manager)
    found = next(i for i in value['check']['items'] if i['rule'] == 'rest_day')
    assert (found['level'], found['worker_code'], found['dates']) == ('block', codes[0], DAYS)
    assert '12/7（一）到12/13（日）' in found['detail']
    response = manager.post(BASE, json=body(value, confirm_token='a' * 64))
    assert response.status_code == 409 and '1 項必須修正' in response.json()['error']
    assert manager.get(BASE).json() == {'items': []}

    save(manager, {d: {'早班': [0]} for d in DAYS[:6]})
    value = draft(manager)
    assert levels(value)['rest_day'] == 'warn' and value['check']['can_publish'] is True
    assert manager.post(BASE, json=body(value)).status_code == 409
    assert manager.post(BASE, json=body(value, confirm_token='a' * 64)).status_code == 409
    assert manager.post(BASE, json=body(value, confirm_token=value['check']['confirm_token'])).status_code == 200


def test_short_interval_is_described_and_includes_previous_publication():
    manager = signed()
    codes = save(manager, {DAYS[6]: {'晚班': [0]}})
    first = draft(manager)
    assert manager.post(BASE, json=body(first)).status_code == 200
    save(manager, {'2026-12-14': {'早班': [0]}, '2026-12-16': {'晚班': [1]}, '2026-12-17': {'早班': [1]}}, start='2026-12-14')
    value = draft(manager, '/api/publications/2026-12-14')
    found = [i for i in value['check']['items'] if i['rule'] == 'rest_interval']
    assert [(i['worker_code'], i['dates']) for i in found] == [(codes[0], ['2026-12-14']), (codes[1], ['2026-12-16', '2026-12-17'])]
    assert found[1]['detail'] == '12/16 晚班 23:00 下班，12/17 早班 07:00 上班，只隔 8 小時。'


def test_unreadable_time_is_not_reported_as_safe():
    manager = signed()
    save(manager, {DAYS[0]: {'彈性': [0]}}, types=[{'name': '彈性', 'time': '看情況', 'color': 'mid'}])
    value = draft(manager)
    assert levels(value)['rest_interval_unknown'] == 'warn' and 'rest_interval' not in levels(value)


@pytest.mark.parametrize('status,span,level', [('approved', 'full', 'block'), ('approved', 'am', 'warn'), ('pending', 'full', 'warn'), ('withdrawn', 'full', None)])
def test_leave_conflicts(status, span, level):
    manager = signed()
    codes = save(manager, {DAYS[0]: {'早班': [0]}})
    with auth.database() as db:
        db.execute('INSERT INTO leave_requests (code,kind,date,span,reason,status,created_at) VALUES (?,?,?,?,?,?,?)', (codes[0], '事假', DAYS[0], span, '私人原因', status, ''))
        db.execute('INSERT INTO leave_requests (code,kind,date,span,reason,status,created_at) VALUES (?,?,?,?,?,?,?)', (codes[1], '特休', DAYS[0], 'full', '', 'approved', ''))
    value = draft(manager)
    found = [i for i in value['check']['items'] if i['rule'].startswith('leave')]
    if level is None:
        assert [i['level'] for i in found] == ['ok'] and '1 筆已核准' in found[0]['detail']
    else:
        assert [(i['level'], i['worker_code']) for i in found] == [(level, codes[0])]
    assert '私人原因' not in json.dumps(value, ensure_ascii=False)


def test_new_conflict_after_review_requires_new_confirmation():
    manager = signed()
    codes = save(manager, {d: {'早班': [0]} for d in DAYS[:6]})
    reviewed = draft(manager)
    with auth.database() as db:
        db.execute('INSERT INTO leave_requests (code,kind,date,span,reason,status,created_at) VALUES (?,?,?,?,?,?,?)', (codes[0], '病假', DAYS[1], 'full', '', 'pending', ''))
    request = body(reviewed, confirm_token=reviewed['check']['confirm_token'])
    assert manager.post(BASE, json=request).status_code == 409
    latest = draft(manager)
    assert latest['revision'] == reviewed['revision']
    request = body(latest, confirm_token=latest['check']['confirm_token'])
    first = manager.post(BASE, json=request)
    assert first.status_code == 200
    # 重送同一份已發布內容不受之後新增的請假影響，也不重複通知。
    with auth.database() as db:
        db.execute("UPDATE leave_requests SET status='approved'")
    assert manager.post(BASE, json=request).json() == first.json()


def test_same_name_listed_with_codes():
    manager = signed()
    plan = {DAYS[0]: {'早班': [0]}, DAYS[1]: {'早班': [1]}}
    save(manager, plan)  # 先配發編號，之後才能改成同名
    codes = save(manager, plan, names=('陳星禾', '陳星禾'))
    found = next(i for i in draft(manager)['check']['items'] if i['rule'] == 'same_name')
    assert found['detail'] == f'陳星禾：{codes[0]}、{codes[1]}。'


def test_response_matches_contract():
    manager = signed()
    save(manager, {d: {'早班': [0]} for d in DAYS})
    check = draft(manager)['check']
    schemas = json.loads(Path('contracts/openapi.json').read_text())['components']['schemas']
    for value, name in ((check, 'PublicationCheck'), (check['items'][0], 'PublicationCheckItem')):
        assert set(value) == set(schemas[name]['required']) == set(schemas[name]['properties'])


def test_pairs_only_cover_adjacent_days_and_known_times():
    shifts = Workspace.model_validate({'start': WEEK, 'workers': [], 'types': [*TYPES, {'name': '彈性', 'time': '看情況', 'color': 'mid'}], 'demand': {}}).payload()['shifts']
    pairs = short_rest_pairs(shifts, TYPES)
    assert pairs[f'{DAYS[0]}_晚班'] == [f'{DAYS[1]}_早班'] and len(pairs) == 6
    # 剛好 11 小時不算不足。
    assert short_rest_pairs(shifts, [{'name': '早班', 'time': '10:00–18:00'}, {'name': '晚班', 'time': '15:00–23:00'}]) == {}


def test_solver_avoids_rest_problems_when_possible_and_keeps_demand():
    data = demo.workspace()
    payload = Workspace.model_validate(data).payload()
    result = solve_schedule(payload, data['types'])
    shifts = {}
    rest_interval.collect(result['assignments'], data['types'], 'current', shifts)
    assert all(not rest_interval.check_worker(rows)[0] for rows in shifts.values())
    demand = {s['id']: s['demand'] for s in payload['shifts']}
    assert all(len(a['worker_ids']) == demand[a['shift_id']] for a in result['assignments'])


def test_solver_still_returns_schedule_when_problem_is_unavoidable():
    data = {'start': WEEK, 'workers': [{'name': '一人', 'max': 7, 'types': ['早班', '晚班'], 'days': list(range(7))}], 'types': TYPES,
            'demand': {f'{d}_{"晚班" if i % 2 == 0 else "早班"}': 1 for i, d in enumerate(DAYS)}}
    result = solve_schedule(Workspace.model_validate(data).payload(), TYPES)
    assert result['status'] == 'feasible'
    shifts = {}
    rest_interval.collect(result['assignments'], TYPES, 'current', shifts)
    assert len(rest_rules.dates_of(shifts['一人'])) == 7 and len(rest_interval.check_worker(shifts['一人'])[0]) == 3


def test_items_have_unique_ids():
    snapshot = {'workers': [{'code': 'E-001', 'name': '甲'}], 'types': TYPES,
                'result': {'assignments': [{'shift_id': f'{d}_{"晚班" if i % 2 == 0 else "早班"}', 'date': d, 'worker_ids': ['E-001']} for i, d in enumerate(DAYS)]}}
    with auth.database() as db:
        value = publish_check.build(db, date.fromisoformat(WEEK), snapshot)
    assert len({i['id'] for i in value['items']}) == len(value['items']) and value['counts'] == {'ok': 2, 'warn': 3, 'block': 1}
