# SHIFT-S022：後端員工打卡

日期：2026-12-22。分支：`feat/SHIFT-S022-*`（工作樹 shiftflow-SHIFT-S022，基底為最新 origin/develop）。狀態：後端完成，待 Code Review 與人工驗收；未 commit、push、開 PR。

## 這是什麼

員工用手機按「上班」「下班」，後端記錄時間並與班表上自己當天的班別比對，判定正常、遲到、早退。只含後端與 OpenAPI，不含前端畫面。設計稿依據：`ShiftFlowMobile2`（上班打卡、「提早 8 分鐘」「遲到 6 分」）、`SFStatesA`／`SFStatesMobileA`／`SFStatesMobileC`（離線時打卡先存手機、恢復後上傳）、`SFAbsence`（店長當日出勤列表）。

## API（契約已寫入 `backend/contracts/openapi.json`）

| 方法與路徑 | 角色 | 用途 |
| --- | --- | --- |
| `POST /api/attendance/punch` | 已連結員工的登入者 | `kind=in／out`，選填 `client_time`（含時區，供離線補傳）與 `Idempotency-Key` 標頭（重送保護）；成功 201 回傳該組紀錄與比對 |
| `GET /api/attendance/me?from&to` | 同上 | 本人狀態（idle／working）、下一個班別、期間內紀錄（預設近 14 天、最多 62 天） |
| `GET /api/attendance?date` | 僅 manager | 單日班表比對：每個班別一列（upcoming／no_punch 或實際打卡結果）加未排班卻打卡者 |

錯誤：401 未登入、403 無權限／帳號未連結員工／員工已停用、409 打卡順序錯（重複上班、未上班就下班）或同一識別碼內容不同、413、422、429（沿用寫入限流）。

## 實作重點

- `backend/app/attendance.py`、`attendance_http.py`；沿用既有 SQLite（`auth.database()`），新增 `punches` 表（`auth.py` 建表），`demo.reset()` 一併清除（有測試）。
- 身分只來自登入帳號連結的員工（沿用 `availability.own_code`），manager 也不能替他人打卡。
- 遲到、早退於**讀取時**依打卡當下存下的班別快照計算，不存結果；規則常數集中在 `attendance.py` 頂端。比較以分鐘為單位（捨去秒）。
- 夜班跨午夜：上班時比對前一日、當日、次日的班別；下班配對最近一筆未下班的上班。
- 時區固定臺灣 UTC+8，輸出一律帶 `+08:00`。
- 班表來源集中在 `shifts_for()`：目前讀工作區最新排班結果（`workspace.result`），**尚未區分草稿與發布**；SHIFT-S030（發布班表，PR #23）合併後只需改這個函式。未複製 S030 的任何程式。

## 驗證（實際執行）

- `pytest tests/test_attendance.py`：21 passed。涵蓋準時／遲到／早退／秒數邊界、跨午夜夜班、順序衝突、未排班、漏下班、離線時間規則、非法輸入不寫入、未登入／manager 未連結／viewer 看管理者清單／缺 CSRF／員工停用、期間驗證、單日比對、示範重置清除、OpenAPI 與模型及實際回應欄位一致。
- 全套後端（自己的臨時 postgres:16-alpine 容器、隨機埠，先 `alembic upgrade head` 成功）：166 passed、1 failed。失敗為 `test_scheduling_http.py::test_ui_and_local_vue_available`，原因是本工作樹沒有 `frontend/node_modules`（未安裝依賴），stash 我的修改後同樣失敗，與本任務無關。含先前缺 DATABASE_URL 的 2 項 PostgreSQL 測試此次皆通過。
- `node scripts/check-standard.mjs`、`node workspace-packages/engineering-standard/scripts/check.mjs`：通過；`git diff --check` 通過。容器已移除。
- 未做：瀏覽器／畫面（本任務無前端）、遠端 CI、人工驗收。

## 2026-12-23 審查修正

**班別時間無法解析**：班別時間是自由文字，`99:00–15:00`、`07:60–15:00` 會讓打卡與管理者當日查詢失敗。現在視為不可比對並略過，其他班別與打卡照常；在這種班別打卡會記為 `unscheduled`，沒有打卡時當日列表不會出現該班別（與原本寫自由文字的班別相同）。

**打卡重送**：下班成功但回應遺失、員工再次上班後，重送原下班請求會結束新的上班紀錄。

- 用戶端為每次打卡產生一個 `Idempotency-Key`（8～128 個英數字或 `._-`，建議 UUID），重送時沿用。本 Repo 原本沒有類似慣例，採此最小設計。
- 同一員工以相同內容重送，回傳同一筆紀錄的目前狀態（201），不新增；`kind` 或 `client_time` 不同回 409。先查識別碼再驗證時間，超過 24 小時補傳時間後重送仍找得到原紀錄。
- 新增 `punch_requests` 表，主鍵（員工編號、識別碼）為資料庫唯一限制，並記下對應的打卡編號；已納入示範重置。
- 舊資料庫升級：沿用 `auth.database()` 的 `CREATE TABLE IF NOT EXISTS`，不修改 `punches`，既有紀錄不變（有測試）。
- 限制：識別碼為選填，以免破壞既有呼叫端；**未帶時仍無法辨識重送**，會自動重送的用戶端都應帶上。被拒絕的請求（409、422 等）不佔用識別碼，重送會重新判斷。舊紀錄沒有識別碼，不能追溯。

驗證：新增測試在修正前失敗；臨時 PostgreSQL 18.3 執行 `alembic upgrade head` 後，後端全套 `pytest -q` 208 passed，前端 83 passed，兩項規範與差異檢查通過。

## 待決定事項（工單與設計稿未寫，已用暫定值並可一行調整）

1. 遲到寬限：暫為 0 分鐘（設計稿 07:06 顯示遲到 6 分）。建議維持 0，或由店長設定。
2. 可提早打上班卡：暫為班別開始前 180 分鐘。建議 60～180 分鐘。
3. 沒有對應班別的打卡：暫為允許記錄並標 `unscheduled`。建議維持（避免員工打不了卡），由店長在當日列表處理。
4. 漏打下班：暫只標 `missing_out`，不自動補。建議由店長補登／更正，另開工單（含稽核紀錄）。
5. 離線補傳時間窗：最多早於伺服器 24 小時、晚於 5 分鐘誤差。建議維持。
6. 定位範圍（設計稿「在信義店範圍內」）：本次不收座標，因門市資料沒有座標且涉及個資。建議另開工單決定門市座標、半徑與是否保存位置。
7. 打卡更正／店長補登、加班與工時計算（SFReport）：不在本工單。
8. 班表來源是否限已發布班表：待 SHIFT-S030 合併後決定，建議只比對已發布班表。
9. 離線重送：後端已支援 `Idempotency-Key`（見上方審查修正），目前為選填。是否改為必填待前端打卡工單決定；建議前端一律帶上後再改。

## 修改檔案

`backend/app/attendance.py`、`backend/app/attendance_http.py`（新增）；`backend/app/auth.py`（punches 表）、`auth_http.py`（保護路徑與寫入限流）、`demo.py`（重置）、`main.py`（掛載）；`backend/contracts/openapi.json`（只新增）；`backend/tests/test_attendance.py`（新增）；`docs/progress.md`。Portal 未修改，待派工者同步工單與全域進度。
