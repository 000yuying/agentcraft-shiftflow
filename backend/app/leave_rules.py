"""勞基法假別規則與特休年資計算（SHIFT-S058）；純計算，不寫入資料庫。

法條出處（全國法規資料庫，2026-12-22 查閱）：
- 特休日數：勞動基準法第 38 條第 1 項第 1～6 款。
- 年資起算：勞動基準法施行細則第 5 條「自受僱當日起算」。
- 特休期間（週年制）：勞動基準法施行細則第 24 條第 2 項第 1 款。
- 「滿 N 個月」的末日：民法第 121 條第 2 項（最後之月無相當日者，以其月之末日為期間之末日）。
- 滿 10 年為 16 日：勞動部特別休假日數試算系統 https://calcr2.mol.gov.tw/RestDays 。
曆年制分段比例、部分工時比例、已休與剩餘日數都尚待決定，這裡不計算，見 docs/ai/SHIFT-S058.md。
"""
from calendar import monthrange
from datetime import date, datetime, timedelta, timezone

TAIPEI = timezone(timedelta(hours=8))  # 臺灣無日光節約時間，避免依賴系統 tzdata。
LSA_38 = 'https://law.moj.gov.tw/LawClass/LawSingle.aspx?pcode=N0030001&flno=38'
PART_TIME = ('兼職', '工讀')


def _source(law, article, url):
    return {'law': law, 'article': article, 'url': url}


LEAVE_RULE = 'https://law.moj.gov.tw/LawClass/LawAll.aspx?pcode=N0030006'
GENDER_EQUALITY = 'https://law.moj.gov.tw/LawClass/LawAll.aspx?pcode=N0030014'

# 年資門檻（月）、條款與法定日數；10 年以上每滿 1 年另加 1 日，至 30 日為止（第 6 款）。
STEPS = ((6, '第1項第1款', 3), (12, '第1項第2款', 7), (24, '第1項第3款', 10),
         (36, '第1項第4款', 14), (60, '第1項第5款', 15), (120, '第1項第6款', 16))

# status：confirmed 為已核對現行條文；pending 為現行條文與設計稿不一致或修正尚未施行，須人工決定。
KINDS = (
    {'key': 'annual', 'name': '特別休假', 'allowance': '依年資 3～30 日', 'pay': '工資照給',
     'sources': [_source('勞動基準法', '第38條', LSA_38)], 'status': 'confirmed',
     'note': '年度終結或契約終止未休日數應發給工資；雙方協商可遞延至次一年度（第38條第4項）。'},
    {'key': 'sick', 'name': '普通傷病假', 'allowance': '未住院一年合計 30 日內', 'pay': '一年內未超過 30 日部分，工資折半發給',
     'sources': [_source('勞工請假規則', '第4條', LEAVE_RULE)], 'status': 'confirmed',
     'note': '住院者二年內合計不得超過一年；未住院與住院合計二年內不得超過一年。'},
    {'key': 'personal', 'name': '事假', 'allowance': '一年合計 14 日', 'pay': '不給工資',
     'sources': [_source('勞工請假規則', '第7條', LEAVE_RULE)], 'status': 'confirmed', 'note': ''},
    {'key': 'marriage', 'name': '婚假', 'allowance': '14 日', 'pay': '工資照給',
     'sources': [_source('勞工請假規則', '第2條', LEAVE_RULE)], 'status': 'pending',
     'note': '2026-09-30 修正、2026-10-01 施行，由 8 日改為 14 日；設計稿仍寫 8 天。施行前已結婚者如何適用待決定。'},
    {'key': 'bereavement', 'name': '喪假', 'allowance': '依親屬關係 8／6／3 日', 'pay': '工資照給',
     'sources': [_source('勞工請假規則', '第3條', LEAVE_RULE)], 'status': 'confirmed',
     'note': '父母、養父母、繼父母、配偶 8 日；祖父母、子女、配偶之父母等 6 日；曾祖父母、兄弟姊妹、配偶之祖父母 3 日。'},
    {'key': 'official', 'name': '公假', 'allowance': '視實際需要', 'pay': '工資照給',
     'sources': [_source('勞工請假規則', '第8條', LEAVE_RULE)], 'status': 'confirmed', 'note': '依法令規定應給予者。'},
    {'key': 'occupational', 'name': '公傷病假', 'allowance': '醫療期間', 'pay': '雇主按原領工資數額補償',
     'sources': [_source('勞工請假規則', '第6條', LEAVE_RULE),
                 _source('勞動基準法', '第59條第2款', 'https://law.moj.gov.tw/LawClass/LawSingle.aspx?pcode=N0030001&flno=59')],
     'status': 'confirmed', 'note': ''},
    {'key': 'menstrual', 'name': '生理假', 'allowance': '每月 1 日', 'pay': '薪資減半發給',
     'sources': [_source('性別平等工作法', '第14條', GENDER_EQUALITY)], 'status': 'confirmed',
     'note': '全年未逾 3 日不併入病假，其餘併入病假計算。'},
    {'key': 'family_care', 'name': '家庭照顧假', 'allowance': '全年 7 日', 'pay': '依事假規定',
     'sources': [_source('性別平等工作法', '第20條', GENDER_EQUALITY)], 'status': 'confirmed', 'note': '日數併入事假計算。'},
    {'key': 'maternity', 'name': '產假', 'allowance': '分娩前後 8 星期；妊娠 3 個月以上流產 4 星期', 'pay': '受僱滿 6 個月工資照給，未滿減半',
     'sources': [_source('勞動基準法', '第50條', 'https://law.moj.gov.tw/LawClass/LawSingle.aspx?pcode=N0030001&flno=50'),
                 _source('性別平等工作法', '第15條', GENDER_EQUALITY)], 'status': 'pending',
     'note': '性別平等工作法 2026-12-02 修正第15條為 14 星期，施行日期由行政院另定，目前尚未施行；何時切換待決定。'},
    {'key': 'paternity', 'name': '陪產檢及陪產假', 'allowance': '待確認', 'pay': '薪資照給',
     'sources': [_source('性別平等工作法', '第15條', GENDER_EQUALITY)], 'status': 'pending',
     'note': '2026-12-02 修正條文為 14 日但尚未施行；現行施行版本日數（設計稿寫 7 天）尚未逐字核對，待決定。'},
)


def today():
    return datetime.now(TAIPEI).date()


def reached(hired, months):
    """受僱滿 months 個月的那一天（民法第121條第2項）；最後之月無相當日時為次月 1 日。"""
    index = hired.month - 1 + months
    year, month = hired.year + index // 12, index % 12 + 1
    if hired.day <= monthrange(year, month)[1]:
        return date(year, month, hired.day)
    return date(year + month // 12, month % 12 + 1, 1)


def completed_months(hired, on):
    months = (on.year - hired.year) * 12 + on.month - hired.month
    while months > 0 and reached(hired, months) > on:
        months -= 1
    return max(months, 0)


def entitlement(months):
    """勞動基準法第38條第1項：回傳（法定日數, 條款）；未滿 6 個月為（0, None）。"""
    if months < 6:
        return 0, None
    if months >= 120:
        return min(30, 15 + months // 12 - 9), '第1項第6款'
    threshold, clause, days = [s for s in STEPS if s[0] <= months][-1]
    return days, clause


def _next_step(hired, months):
    days = entitlement(months)[0]
    if days >= 30:
        return None
    target = months + 1
    while entitlement(target)[0] == days:
        target = next(s[0] for s in STEPS if s[0] > target) if target < 120 else (target // 12 + 1) * 12
    return {'reached_on': reached(hired, target).isoformat(), 'days': entitlement(target)[0]}


def annual_leave(worker, on):
    """單一員工在 on 當天的週年制特休；只用到職日，不推測未提供的資料。"""
    base = {'code': worker['code'], 'name': worker['name'], 'employment_type': worker.get('employment_type'),
            'active': worker.get('active', True), 'hired_on': worker.get('hired_on'), 'on': on.isoformat(),
            'method': 'anniversary', 'part_time_ratio_required': worker.get('employment_type') in PART_TIME,
            'status': 'missing_hire_date', 'seniority': None, 'statutory_days': None, 'legal_basis': None,
            'period_start': None, 'period_end': None, 'next': None}
    if not base['hired_on']:
        return base
    hired = date.fromisoformat(base['hired_on'])
    if hired > on:
        return {**base, 'status': 'not_yet_hired'}
    months = completed_months(hired, on)
    days, clause = entitlement(months)
    value = {**base, 'seniority': {'years': months // 12, 'months': months % 12, 'total_months': months},
             'statutory_days': days, 'next': _next_step(hired, months)}
    if not clause:
        return {**value, 'status': 'not_eligible'}
    # 施行細則第24條第2項第1款：滿 6 個月未滿 1 年為取得權利後 6 個月；其後為每一週年。
    # 月底到職時「取得權利後 6 個月」可能比滿 1 年前一日晚 1～3 日，條文未寫明如何銜接；
    # 目前與勞動部試算系統一致，算到滿 1 年前一日，待人工決定（docs/ai/SHIFT-S058.md）。
    start = 6 if months < 12 else months // 12 * 12
    end = 12 if months < 12 else start + 12
    return {**value, 'status': 'eligible', 'legal_basis': f'勞動基準法第38條{clause}',
            'period_start': reached(hired, start).isoformat(),
            'period_end': (reached(hired, end) - timedelta(days=1)).isoformat()}


def catalog():
    return {'kinds': [dict(k) for k in KINDS],
            'annual_leave_steps': [{'months': m, 'clause': c, 'days': d} for m, c, d in STEPS],
            'annual_leave_max_days': 30, 'method': 'anniversary',
            'notes': ['以下為法定最低標準，公司可給得更多。',
                      '曆年制、部分工時比例、已休與剩餘日數尚未提供，待決定。']}
