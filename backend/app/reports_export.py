"""SHIFT-S062 給會計的工時表（Excel 可直接開啟的 CSV）。

工時與金額一律取自 reports.hours()／reports.pay_estimate()，本模組只負責排版，不另做計算規則。
"""
import csv
import io
from decimal import Decimal
from urllib.parse import quote
from . import reports

# 試算表會把這些開頭的儲存格當成公式（含全形符號）；一律加單引號改為純文字。
FORMULA_PREFIXES = ('=', '+', '-', '@', '\t', '\r', '\n', '＝', '＋', '－', '＠')
STATUS = {'feasible': '已排班', 'infeasible': '無可行班表', 'unknown': '求解未完成', None: '尚未排班'}
HEADER = ['員工編號', '姓名', '僱用類型', '在職', '週起日', '週迄日', '班表狀態', '班次數', '排定分鐘數', '排定時數',
          '無法換算班次數', '工時完整', '每週工時上限', '超過每週上限']
PAY_HEADER = ['時薪', '預估基本薪資（未含加班等加給）']


def cell(value):
    if value is None:
        return ''
    if isinstance(value, bool):
        return '是' if value else '否'
    if isinstance(value, str) and (value.startswith(FORMULA_PREFIXES) or value.lstrip().startswith(FORMULA_PREFIXES)):
        return "'" + value
    return value


def render(report, pay=None):
    """回傳 UTF-8（含 BOM）位元組；pay 為同一交易內的 pay_estimate 結果。"""
    buffer = io.StringIO()
    writer = csv.writer(buffer)  # 預設 RFC 4180 引號規則與 CRLF 換行
    writer.writerow(HEADER + (PAY_HEADER if pay else []))
    paid = {i['code']: i for i in pay['items']} if pay else {}
    for i in report['items']:
        row = [i['code'], i['name'], i['employment_type'], i['active'], report['week_start'], report['week_end'],
               STATUS[report['schedule_status']], i['shift_count'], i['scheduled_minutes'],
               # 只是分鐘數的單位換算（小數 2 位）；核對以排定分鐘數為準。
               reports.money(Decimal(i['scheduled_minutes']) / 60),
               i['unparsed_shift_count'], not i['unparsed_shift_count'], i['weekly_hours_limit'],
               i['exceeds_weekly_hours_limit']]
        if pay:
            row += [paid[i['code']]['hourly_rate'], paid[i['code']]['base_pay']]
        writer.writerow([cell(v) for v in row])
    return buffer.getvalue().encode('utf-8-sig')


def disposition(report, with_pay):
    """檔名只由固定文字與已驗證的週起迄日組成，不含任何使用者輸入。"""
    period = f"{report['week_start']}_{report['week_end']}" if report['week_start'] else None
    kind, label = ('pay', '工時薪資表') if with_pay else ('hours', '工時表')
    plain = f"shiftflow-{kind}-{period or 'empty'}.csv"
    name = f"ShiftFlow_{label}_{period or '無班表'}.csv"
    return f"attachment; filename=\"{plain}\"; filename*=UTF-8''{quote(name)}"
