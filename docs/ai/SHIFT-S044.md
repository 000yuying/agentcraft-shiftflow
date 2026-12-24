# SHIFT-S044：七休一與連續上班天數警示（後端）

> 狀態：後端實作與自動測試完成，待人工驗收；日期：2026-12-22。分支：feat/SHIFT-S044-seven-day-rest-warning（基於最新 develop）。
> 依據：設計畫板「七個產品功能與情境總表」SF-15，以及 SFRules／SFRulesMobile／SFPublish 三頁；工單 SHIFT-S044（只含後端）。

## 這是什麼

勞基法要求每 7 天至少 1 天例假。新增唯讀 API `GET /api/schedules/rest-check`：讀取目前已保存的可行班表，算出每位在職員工在目標週內連續上班幾天，連續 6 天為「提醒（warn）」、連續 7 天為「必須修正（block）」並讓 `can_publish` 為 false，供前端畫連續天數色條與發布前檢查清單使用。

## 文件與程式核對（落差）

1. 工單背景寫「設計稿在同一畫板的 ShiftFlow 頁」，實際規則畫面在 SFRules／SFRulesMobile，發布檢查在 SFPublish；已以這三頁為準。
2. 工單未載明門檻。設計稿：桌機連續 6 天黃色、7 天紅色並標「必須修正才能發布」；手機稿另有「已連續上班 5 天，週六固定例假」的提醒文案，與 6 天門檻不一致（見待決定）。
3. 設計稿色條顯示 14 天（含上一週），但後端目前只保存單一週的工作區與班表，沒有歷史週資料，無法跨週累計。以 `open_start`／`open_end` 標示區間貼著週邊界。
4. 工單與派工指示提到 PostgreSQL，實際產品資料（工作區、員工、班表）存在 SQLite（`backend/app/auth.py` 的 `database()`），PostgreSQL 目前只有 `schedule_runs` 初始表與 `/ready` 使用。本功能只讀既有資料，沒有新增資料表，因此不需 migration 與示範重置調整。
5. 登入保護由 `auth_http.py` 內寫死的路徑清單決定；為避免改共用檔，端點放在已受保護的 `/api/schedules` 前綴下（檢視者可讀、無需管理者）。

## 實作

- `backend/app/rest_rules.py`：純計算與報表組裝（`check_worker`、`report`）。
- `backend/app/rest_rules_http.py`：HTTP 邊界；`main.py` 結尾追加 2 行安裝。
- `backend/contracts/openapi.json`：只追加新路徑與 RestCheck* 五個 schema。
- `backend/tests/test_rest_rules.py`：10 個測試，含 OpenAPI 形狀核對。
- 規則：以班表 `date`（開始日）計入該日，跨日夜班依 SF-13 算開始那天；同一天多班只算上班一天；已停用員工不列入；唯讀，不寫資料庫（BEGIN IMMEDIATE 只為套用既有舊資料編號轉換 `staff.migrate`，與 GET /api/workspace 相同）。
- 回應：`status`（全體最嚴重等級）、`can_publish`、`counts`、`items[]`（`code`、`name`、`level`、`max_run`、`work_days`、逐日 `days[]`、只含 warn／block 的 `runs[]`）。
- 錯誤：未登入 401；沒有工作區或沒有可行班表 404（固定中文訊息）；其他方法 405。

## 驗證

見最終回報；指令為在 backend 以臨時 PostgreSQL 容器設定 DATABASE_URL、`alembic upgrade head` 後執行 `pytest -q tests`。結果：154 通過、2 失敗；失敗項為 `test_scheduling_http.py::test_ui_and_local_vue_available`（本工作樹未安裝 frontend/node_modules，屬環境因素，非本修改造成）與當時筆誤的純函式測試（已修正，重跑 `tests/test_rest_rules.py tests/test_api_contract.py` 共 14 通過）。未重跑全套，不宣稱全綠。

## 限制與待決定

- 門檻 6／7 天、手機稿 5 天提醒、「連續」是否以曆週為界、是否把違規併入發布 API 的阻擋，皆待本人決定（見回報）。
- 本分支未整合請假（#26）、發布（#23）；請假日是否算「休」、發布 API 是否呼叫本檢查待那些分支合併後另工單。
- 未 commit、push、開 PR，未修改 Portal。
