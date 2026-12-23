# SHIFT-S034 總部多店總覽（後端）

用途：讓總部一次查看多間門市下一週的人力與班表發布狀態；門市管理者只能看自己的店。前端畫面屬 SHIFT-S035，跨店支援排班屬 SHIFT-S038，本次都不做。

狀態：實作與自動測試完成，待人工驗收；未 commit、push。基底 origin/develop `546432c`。

## 做了什麼

- 門市資料模型：沿用員工資料既有的「主店」「可上班門市」名稱，另在 SQLite 新增 `stores`（固定編號 `ST-001`、班表所屬門市）與 `hq_access`（總部授權帳號）兩張表。只新增、不改寫舊資料，第一次使用時自動建立。
- 業務資料目前存在 SQLite，PostgreSQL 只做就緒檢查，因此本次沒有 Alembic migration，head 仍為 `0001`。
- `GET /api/stores/overview?week_start=YYYY-MM-DD`：可查看的門市清單與彙總。
- `GET /api/stores/{store_id}/overview`：單一門市。無權查看與不存在的編號回覆完全相同（404）。
- 省略 `week_start` 時為臺灣時間的下週一；`generated_at`、`published_at` 以 `+08:00` 回傳。
- 本功能的資料讀取次數不隨門市數增加。既有的舊資料轉換（`staff.migrate`）仍是每位工作區員工查詢一次，本次未修改。

## 權限

| 帳號 | 可查看 |
|---|---|
| 維運者授予總部權限 | 全部門市（唯讀；不改變原角色） |
| 排班管理者（未授權） | 只有自己員工資料的主店；須已連結帳號、啟用中 |
| 檢視者（未授權）、未連結主店的管理者 | 403 |
| 未登入、帳號停用 | 401 |

總部授權的帳號若連結到已停用的員工資料，一律 403。授權只能用指令操作，沒有網頁或 API 入口；示範站重置會一併清除。

## 上線後操作

在 `backend/` 執行（`SHIFTFLOW_AUTH_DB` 須指向實際資料庫）：

```sh
python -m app.store_cli grant-hq <帳號>
python -m app.store_cli revoke-hq <帳號>
python -m app.store_cli schedule-store <門市名稱>   # 指定現行班表屬於哪一店
python -m app.store_cli schedule-store --clear
```

## 設計稿指標與資料來源

| 設計稿指標 | 回應欄位 |
|---|---|
| 門市數、員工數、跨店人數 | `summary.store_count`、`staff_count`、`cross_store_staff_count`（以主店計，未設主店者不計） |
| 店長、門市人數 | `managers`（主店且職別為店長）、`staff_count` |
| 發布狀態、未發布店數、已讀人數 | `schedule.status`、`summary.unpublished_count`、`read_count`／`recipient_count` |
| 覆蓋率、每日實排／需求、缺班 | `coverage_percent`、`days[]`、`shortage` |
| 兼職未設定可上班時段 | `availability_missing_count`（該週有設定報班期限才計算） |

未提供（沒有資料來源，不捏造）：人事成本與營收、規則警示、加班超標、跨店支援借入／借出、發布截止與逾期、推播提醒、匯出工時、待處理事項文字。

## 限制

- 系統只有一份工作區與每週一組發布版，沒有門市欄位。只有被指定的門市有 `schedule`，其他門市為 `null`；整份班表（含其中任何員工）都算在該店。指定是全域設定，查歷史週次也算在目前指定的門市。
- 現行求解器只產生完全滿足需求的班表；無可行班表時 `assigned`、`shortage`、覆蓋率為 `null`，只能用每日 `available`（不含每週最多班數為 0 的員工）對照 `required` 判斷人力不足。因此 `shortage` 目前只會是 0 或 `null`。
- 已發布時指標取最新發布快照；發布後又改草稿不會反映。
- 門市以名稱辨識，員工資料改名會被視為另一間店，需重新指定班表所屬門市。
- 管理者仍可用既有員工 API 查看及修改所有員工（含自己的主店），所以「只能看自己的店」目前只限本次新增的 API。

## 檔案

- 新增：`backend/app/stores.py`、`stores_http.py`、`store_cli.py`、`backend/tests/test_stores.py`、本文件。
- 追加：`backend/app/main.py`、`auth_http.py`（`/api/stores` 需登入）、`demo.py`（重置時清除）、`backend/contracts/openapi.json`、`docs/progress.md`。

## 測試

環境：Python 3.12.13（`agentcraft-worktrees/.venvs/shiftflow`）、本機容器 `postgres:18.3-alpine`（127.0.0.1:55434，測試後已刪除），`DATABASE_URL` 指向該容器。

| 指令 | 結果 |
|---|---|
| `alembic upgrade head`、`alembic check` | 成功，head `0001`，無新的升級操作 |
| `python -m pytest -q`（backend） | 177 通過、0 失敗、2 項既有棄用警告 |
| `npm test`（frontend） | 83 通過、0 失敗 |
| `node scripts/check-standard.mjs`、`node workspace-packages/engineering-standard/scripts/check.mjs` | 通過 |
| `git diff --check` | 通過 |

OpenAPI 由路由雙向契約測試與本次欄位比對測試涵蓋；本機沒有 OpenAPI 規格驗證工具，未另做格式驗證。專案沒有設定 lint 工具。未建置映像、未做瀏覽器驗收。

## 待決定

1. 班表要不要改成每店一份（工作區、報班期限、發布版都要加門市欄位）。目前採「指定一間班表所屬門市」。
2. 是否新增正式的「總部」角色與網頁授權介面。目前為指令授權，不動既有角色。
3. 既有員工、班表、發布 API 是否也要限制管理者只能看自己的店，以及誰可以改主店。
4. 門市員工（檢視者）是否可看自己店的總覽。目前拒絕。
5. 人事成本、營收目標、發布截止日、推播提醒是否要做，需另開工單。

## PR #31 審查修正（2026-12-23）

意見屬實，已用測試重現：每週最多班數為 0 的員工仍算進每日 `available`，但求解器不會排入他們，店長會誤以為人力足夠。現在草稿與發布版都排除這些員工，OpenAPI 說明同步更新，回應格式不變。

測試：新增 1 項，修正前失敗、修正後通過；涵蓋全員 0 班、部分 0 班、需求大於可排人數與發布版。後端全套 178 通過，前端 83 通過，規範檢查通過。環境：Python 3.12 共用虛擬環境、本次自建的 `postgres:18.3-alpine` 容器（只綁 127.0.0.1，用完連同 volume 移除），先執行 `alembic upgrade head`。

限制：`available` 是單日人數，不考慮整週班數是否已被其他日子用完，所以每日人數足夠仍可能排不出班表。
