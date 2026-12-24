"""SHIFT-S058：勞基法第38條特休日數、週年制期間、權限與 OpenAPI 契約。"""
import json
from datetime import date, timedelta
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from app import leave_rules
from app.main import app
from test_auth import signed

SPEC = json.loads(Path('contracts/openapi.json').read_text())


@pytest.mark.parametrize('months,days', [
    (0, 0), (5, 0), (6, 3), (11, 3), (12, 7), (23, 7), (24, 10), (35, 10), (36, 14), (59, 14),
    (60, 15), (119, 15), (120, 16), (131, 16), (132, 17), (191, 21), (276, 29), (288, 30), (600, 30)])
def test_entitlement_follows_article_38(months, days):
    assert leave_rules.entitlement(months)[0] == days


@pytest.mark.parametrize('hired,months,expected', [
    ('2026-01-15', 6, '2026-07-15'),
    ('2026-08-31', 6, '2027-03-01'),  # 2 月無 31 日：2/28 為期間末日，3/1 取得
    ('2024-02-29', 12, '2025-03-01'),
    ('2024-02-29', 48, '2028-02-29'),
    ('2025-12-31', 2, '2026-03-01'),
])
def test_reached_uses_civil_code_121(hired, months, expected):
    assert leave_rules.reached(date.fromisoformat(hired), months).isoformat() == expected


def test_completed_months_boundary():
    hired = date(2026, 1, 15)
    assert leave_rules.completed_months(hired, date(2026, 7, 14)) == 5
    assert leave_rules.completed_months(hired, date(2026, 7, 15)) == 6
    assert leave_rules.completed_months(hired, date(2026, 1, 15)) == 0


def worker(**extra):
    return {'code': 'E-001', 'name': '測試員工', 'employment_type': '正職', 'active': True, 'hired_on': None, **extra}


def test_anniversary_period_matches_design_example():
    # 設計稿 SFLeaveMobile：到職 2023/03/01，2026/12/14 年資 3 年 9 個月、14 天、2027/02/28 到期。
    value = leave_rules.annual_leave(worker(hired_on='2023-03-01'), date(2026, 12, 14))
    assert value['status'] == 'eligible'
    assert value['seniority'] == {'years': 3, 'months': 9, 'total_months': 45}
    assert value['statutory_days'] == 14
    assert value['legal_basis'] == '勞動基準法第38條第1項第4款'
    assert (value['period_start'], value['period_end']) == ('2026-03-01', '2027-02-28')
    assert value['next'] == {'reached_on': '2028-03-01', 'days': 15}
    assert value['part_time_ratio_required'] is False


def test_first_half_year_period_and_ten_years():
    first = leave_rules.annual_leave(worker(hired_on='2026-05-10'), date(2026, 12, 1))
    assert first['statutory_days'] == 3
    assert (first['period_start'], first['period_end']) == ('2026-11-10', '2027-05-09')
    assert first['next'] == {'reached_on': '2027-05-10', 'days': 7}
    ten = leave_rules.annual_leave(worker(hired_on='2016-12-22'), date(2026, 12, 22))
    assert (ten['statutory_days'], ten['legal_basis']) == (16, '勞動基準法第38條第1項第6款')
    assert ten['next'] == {'reached_on': '2027-12-22', 'days': 17}
    top = leave_rules.annual_leave(worker(hired_on='1990-01-01'), date(2026, 12, 22))
    assert (top['statutory_days'], top['next']) == (30, None)


@pytest.mark.parametrize('hired,start,end', [
    # 期限採滿 1 年前一日，與勞動部試算系統的週年制公式一致；是否順延待人工決定，見 docs/ai/SHIFT-S058.md。
    ('2026-08-31', '2027-03-01', '2027-08-30'),
    ('2026-08-30', '2027-03-01', '2027-08-29'),
    ('2026-08-29', '2027-03-01', '2027-08-28'),
    ('2026-03-31', '2026-10-01', '2027-03-30'),
    ('2027-08-29', '2028-02-29', '2028-08-28'),  # 滿 6 個月當月為閏年 2 月
    ('2027-08-31', '2028-03-01', '2028-08-30'),
    ('2024-02-29', '2024-08-29', '2025-02-28'),  # 閏日到職
])
def test_first_period_month_end_and_leap_day(hired, start, end):
    first, last = date.fromisoformat(start), date.fromisoformat(end)
    before = leave_rules.annual_leave(worker(hired_on=hired), first - timedelta(days=1))
    assert before['status'] == 'not_eligible' and before['next'] == {'reached_on': start, 'days': 3}
    for on in (first, last):
        value = leave_rules.annual_leave(worker(hired_on=hired), on)
        assert (value['statutory_days'], value['period_start'], value['period_end']) == (3, start, end)
    # 次日即滿 1 年，新一期 7 日緊接開始，中間沒有空窗。
    after = leave_rules.annual_leave(worker(hired_on=hired), last + timedelta(days=1))
    assert after['statutory_days'] == 7 and after['period_start'] == (last + timedelta(days=1)).isoformat()


def test_not_eligible_missing_and_future():
    part = leave_rules.annual_leave(worker(hired_on='2026-12-01', employment_type='兼職'), date(2026, 12, 14))
    assert part['status'] == 'not_eligible' and part['statutory_days'] == 0
    assert part['period_start'] is None and part['legal_basis'] is None
    assert part['next'] == {'reached_on': '2027-06-01', 'days': 3}
    assert part['part_time_ratio_required'] is True
    assert leave_rules.annual_leave(worker(), date(2026, 12, 14))['status'] == 'missing_hire_date'
    future = leave_rules.annual_leave(worker(hired_on='2027-01-01'), date(2026, 12, 14))
    assert future['status'] == 'not_yet_hired' and future['seniority'] is None


def create(client, name, **extra):
    response = client.post('/api/staff', json={'name': name, 'max': 5, 'types': [], 'days': [], **extra})
    assert response.status_code == 201
    return response.json()['code']


def schema_keys(ref):
    return set(SPEC['components']['schemas'][ref]['required'])


def test_http_permissions_and_contract(monkeypatch):
    assert TestClient(app).get('/api/leave-rules').status_code == 401
    assert TestClient(app).get('/api/leave-rules/annual-leave').status_code == 401
    manager, viewer = signed(), signed('viewer')
    rules = viewer.get('/api/leave-rules')
    assert rules.status_code == 200 and 'no-store' in rules.headers['cache-control']
    assert set(rules.json()) == schema_keys('LeaveRules')
    kinds = rules.json()['kinds']
    assert [k['key'] for k in kinds] == SPEC['components']['schemas']['LeaveKind']['properties']['key']['enum']
    assert all(set(k) == schema_keys('LeaveKind') and k['sources'] for k in kinds)
    assert {k['key'] for k in kinds if k['status'] == 'pending'} == {'marriage', 'maternity', 'paternity'}
    assert viewer.get('/api/leave-rules/annual-leave').status_code == 403
    assert viewer.get('/api/leave-rules/annual-leave/E-001').status_code == 403

    full = create(manager, '林沐晴', hired_on='2023-03-01', employment_type='正職')
    create(manager, '王子瑜', hired_on='2026-12-01', employment_type='兼職')
    create(manager, '陳星禾')
    listing = manager.get('/api/leave-rules/annual-leave?on=2026-12-14')
    assert listing.status_code == 200
    body = listing.json()
    assert set(body) == schema_keys('AnnualLeaveList') and body['total'] == 3
    assert [i['status'] for i in body['items']] == ['eligible', 'not_eligible', 'missing_hire_date']
    assert all(set(i) == schema_keys('AnnualLeave') for i in body['items'])
    detail = manager.get(f'/api/leave-rules/annual-leave/{full}?on=2026-12-14').json()
    assert detail == body['items'][0] and detail['statutory_days'] == 14

    monkeypatch.setattr(leave_rules, 'today', lambda: date(2028, 3, 1))
    assert manager.get(f'/api/leave-rules/annual-leave/{full}').json()['statutory_days'] == 15
    assert manager.get('/api/leave-rules/annual-leave/E-999').status_code == 404
    for bad in ('2026-13-01', '20261214', '1800-01-01', 'x'):
        assert manager.get(f'/api/leave-rules/annual-leave?on={bad}').status_code == 422


def test_routes_declared_in_contract():
    for path in ('/api/leave-rules', '/api/leave-rules/annual-leave', '/api/leave-rules/annual-leave/{code}'):
        assert set(SPEC['paths'][path]) == {'get'}
        assert SPEC['paths'][path]['get']['security'] == [{'localSession': []}]
