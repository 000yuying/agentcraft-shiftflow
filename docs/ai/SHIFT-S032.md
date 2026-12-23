# SHIFT-S032：工時與薪資預估報表（後端）

供派工者、審查者與接手前端（工時報表頁）的人閱讀。更新：2026-12-22；分支：`feat/SHIFT-S032-hours-pay-report-backend`（起點 origin/develop `6e60ab1`）。狀態：待 Code Review 與本人決定下列規則；未 commit、push 或開 PR。

## 這是什麼

店長想知道「這週每個人排了幾小時、大概要付多少錢」。本次提供兩支後端 API：

- **工時彙總**：依目前保存的週班表，算出每位員工的班次數與排定分鐘數。
- **薪資預估**：店長在請求中填入每人時薪，後端算出「排定工時 × 時薪」的基本薪資；時薪不保存。

凡是勞基法或公司規則（加班、休息日、國定假日、夜間、休息扣除、月薪換算、取整）都**沒有**計算，回應用 `excluded` 清單明列，避免被誤當成正式薪資。

## 開工前文件與程式核對（落差）

| 項目 | 文件／設計稿 | 程式現況 | 本次處理 |
| --- | --- | --- | --- |
| 資料來源 | SFReport：「依已發布班表與打卡計算」，以月為期 | 沒有發布班表（SHIFT-S030 PR #23 未合併）、沒有打卡資料；只有單一工作區的一週班表與求解結果 | 以目前保存的工作區＋`feasible` 求解結果為來源，週為單位；不複製 S030 程式 |
| 班別時間 | 設計稿以小時呈現 | `ShiftType.time` 是自由文字（最長 80 字），舊資料轉換會填「未提供時段」 | 只解析 `HH:MM–HH:MM`／`HH:MM-HH:MM`，與前端 `shiftHours()` 同規則並以 Node 實測比對；無法解析者回報 `minutes: null`、`unparsed_shift_count` 與 `complete: false`，不猜時數 |
| 薪資資料 | SFReport 有月薪 48,000、時薪 200；SFStaff「門市與薪資」分頁 | 員工資料沒有月薪、時薪欄位（SHIFT-S037 記錄為「尚未開放」） | 不新增薪資欄位；時薪由請求提供、不保存 |
| 計算規則 | SFReport 註記：加班前 2 小時 ×1.34、再 2 小時 ×1.67；休息日同加班倍率；國定假日加倍（SF-23）；月薪 ÷240；夜間 22–06 | 工單未明定任何數字 | 依派工指示不採用，全部列為待決定 |
| 上限提示 | 「加班接近或超過上限」 | 員工資料有店長自填的 `weekly_hours_limit` | 只回報「排定工時是否超過該員工自填上限」；「接近」門檻待決定 |
| 文件 | README、backend/README 寫「不計算實際工時」 | — | 本次未改 README（範圍限後端程式、契約、測試與交接）；合併前建議另補一句說明 |

## API

沿用既有登入 Cookie、同來源檢查、CSRF、manager 權限、128 KiB 上限與每 IP 每分鐘 60 次寫入限流；錯誤為 `{"error": "中文訊息"}`。

| 方法 | 路徑 | 用途 | 主要狀態碼 |
| --- | --- | --- | --- |
| GET | `/api/reports/hours` | 目前班表工時彙總 | 200、401、403（viewer） |
| POST | `/api/reports/pay-estimate` | 以指定時薪估算基本薪資 | 200、401、403（viewer／來源／CSRF）、413、422、429 |

工時以**分鐘整數**回傳（例如 480 = 8 小時），由前端格式化，避免小數誤差。跨日班（如 23:00–07:00）整段計入開始日。只有 `feasible` 結果列入；未求解、`infeasible`、`unknown` 時工時為 0，`schedule_status` 告知原因。

薪資預估請求範例：

```json
{"hourly_rates": {"E-001": 200, "E-002": 190}}
```

- 時薪為 1～100000 的整數（新臺幣／小時）；上限只為擋下明顯打錯，不代表法定或公司規則，也不檢查基本工資。
- 員工編號不在目前班表、非整數、字串、布林、多餘欄位 → 422。
- `base_pay` = 排定分鐘 × 時薪 ÷ 60，四捨五入到小數 2 位（字串，如 `"2928.00"`）；`total_base_pay` 為各人四捨五入後加總。
- 未提供時薪者列在 `missing_rates`；含無法解析班別者 `base_pay` 為 `null`；兩者任一成立 `complete` 為 `false`。

契約見 `backend/contracts/openapi.json`（只新增 2 個路徑與 6 個結構：HoursReportShift、HoursReportItem、HoursReport、PayEstimateRequest、PayEstimateItem、PayEstimateResult）。

## 修改檔案

- `backend/app/reports.py`（新增）：時段解析、工時彙總、薪資預估。
- `backend/app/reports_http.py`（新增）：HTTP 邊界。
- `backend/app/auth_http.py`：`/api/reports` 納入登入保護、manager 限定與寫入限流（3 行）。
- `backend/app/main.py`：註冊報表路由。
- `backend/contracts/openapi.json`：只新增。
- `backend/tests/test_reports.py`（新增，36 項）。
- 本文件與 `docs/progress.md` 本任務段落。

沒有新增資料表、套件、遷移或部署設定，因此示範重置不需調整；另以測試確認示範重置後報表可用且完整（12 人、42 班次、全部可解析）。

## 測試

實際執行（venv：`shiftflow-SHIFT-S037/backend/.venv`；自開臨時 PostgreSQL 容器 `shiftflow-s032-pg`，postgres:17-alpine，127.0.0.1 隨機埠，用完已移除）：

| 指令 | 結果 |
| --- | --- |
| `alembic upgrade head`、`alembic current` | 退出碼 0；`0001 (head)` |
| `python -m pytest -q tests/test_reports.py` | 36 passed |
| `python -m pytest -q`（後端全套） | 181 passed、1 failed、2 個既有棄用警告 |
| `node scripts/check-standard.mjs` | 退出碼 0，工程規範引用 0.3.0 一致 |
| `node workspace-packages/engineering-standard/scripts/check.mjs` | 退出碼 0 |

唯一失敗為 `test_scheduling_http.py::test_ui_and_local_vue_available`：本工作樹未安裝 `frontend/node_modules`，找不到 `vue.esm-browser.prod.js`，與本次修改無關；依「不加依賴」未安裝。

`test_reports.py` 涵蓋：與前端 `shiftHours()` 14 種字串逐一比對（含跨日、0 分鐘、24:00、7:00、全形破折號、自由文字、空字串）；彙總數值、跨日歸屬、無法解析班別、OpenAPI 結構符合（必要欄位、無多餘欄位、型別、列舉）；每週上限比較（超過、剛好等於、無法判斷）；空工作區、未求解、無解；薪資計算、部分時薪、四捨五入（23.33／23.92）、不保存時薪；11 種 422 輸入、413、非 UTF-8；未登入 401、viewer 403、錯誤來源與缺 CSRF 403；限流 429；示範重置後完整報表。

未執行：前端、瀏覽器、Postman 集合（`postman/` 未同步新增請求）、部署。

## 待人決定（附建議）

```ticket
{"task":"SHIFT-S032","author":"工程","kind":"待人決定","text":"加班費要不要算、怎麼算？設計稿 SFReport 寫「前 2 小時 ×1.34、再 2 小時 ×1.67、休息日同加班倍率、國定假日加倍、月薪 ÷240」，工單未明定，本次未採用。","evidence":["file:docs/ai/SHIFT-S032.md"],"options":[{"label":"先只估基本薪資","why":"目前做法；正式規則待確認法規版本與每日／每週正常工時定義（勞基法第 24、30、32、39 條及施行細則），避免算錯金額"},{"label":"依設計稿倍率實作","why":"需本人確認倍率、每日 8 小時／每週 40 小時的正常工時門檻、休息日 4／8／12 小時計算方式，並提供國定假日清單來源"}],"recommend":1}
{"task":"SHIFT-S032","author":"工程","kind":"待人決定","text":"時薪、月薪要存在哪裡？目前員工資料沒有薪資欄位，本次由請求帶入、不保存。","options":[{"label":"維持請求帶入","why":"不保存薪資個資；前端每次輸入或由會計匯入"},{"label":"員工資料新增薪資欄位","why":"方便但屬敏感個資，需決定誰可看、異動紀錄是否顯示金額、示範資料如何處理"}],"recommend":1}
{"task":"SHIFT-S032","author":"工程","kind":"待人決定","text":"班別時間是自由文字，無法解析的班要怎麼處理？目前回報 null 並標示不完整，不猜時數。","options":[{"label":"維持回報不完整","why":"不猜時數；前端提示店長改成 HH:MM–HH:MM"},{"label":"班別改為結構化起訖時間","why":"需另開工單修改工作區契約與前端編輯，並處理舊資料「未提供時段」"}],"recommend":1}
{"task":"SHIFT-S032","author":"工程","kind":"待人決定","text":"休息時間是否扣除？（勞基法第 35 條：連續工作 4 小時至少休息 30 分鐘）目前排定時段全數計入。","options":[{"label":"全數計入","why":"目前做法，與班別時段一致"},{"label":"依規則扣除","why":"需定義扣除時長、是否計薪與適用班別"}],"recommend":1}
{"task":"SHIFT-S032","author":"工程","kind":"待人決定","text":"跨日班（如 23:00–07:00）目前整段計入開始日；設計稿另有「夜間 22–06」欄位。是否要拆到兩天或單獨統計夜間時數？","options":[{"label":"整段計入開始日、不統計夜間","why":"目前做法，簡單且與排班日期一致"},{"label":"拆日並統計夜間","why":"需確認夜間時段定義與用途（是否加給）"}],"recommend":1}
{"task":"SHIFT-S032","author":"工程","kind":"待人決定","text":"報表期間與來源：設計稿以月、依已發布班表與打卡計算；目前只有單一工作區一週班表。","options":[{"label":"先以目前週班表","why":"本次做法；待 SHIFT-S030 發布班表合併後再改用已發布版本"},{"label":"等發布與打卡功能","why":"資料來源到位後再做月報，本次 API 會改版"}],"recommend":1}
{"task":"SHIFT-S032","author":"工程","kind":"待人決定","text":"金額取整：目前每人四捨五入到小數 2 位、總額為各人加總；設計稿顯示整數元。","options":[{"label":"維持小數 2 位","why":"預估用途、保留精度，前端顯示時再取整"},{"label":"每人四捨五入到元","why":"與設計稿一致，需確認取整方式（四捨五入／無條件捨去）"}],"recommend":1}
{"task":"SHIFT-S032","author":"工程","kind":"待人決定","text":"「加班接近上限」的門檻？目前只回報是否超過員工資料自填的每週工時上限，未定義「接近」。","options":[{"label":"只回報超過","why":"目前做法，不自訂門檻"},{"label":"另訂接近門檻","why":"需本人指定，例如差幾小時或百分比"}],"recommend":1}
```

## 交接

- 前端工時報表頁可直接接 `GET /api/reports/hours`；薪資欄位需先決定薪資來源。
- 前後端時段解析規則一致（以測試比對）；任何一邊修改都要同步。
- Portal 全域進度未更新（派工規定不改 Portal），待派工者同步。
