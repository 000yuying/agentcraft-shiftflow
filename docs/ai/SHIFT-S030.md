# SHIFT-S030 後端：發布班表與通知

## 本次續作（2026-12-21）

狀態：待 Code Review。沿用 `feat/SHIFT-S030-publish-schedule-backend` 與既有獨立工作樹；開工 HEAD `fd7bf73`，Git 工作樹乾淨，沒有 `.codegraph/`。本人表示分支已提交並開 PR；本輪不新增提交、不 push、不加依賴、不合併或部署，不修改前端。

本人於 2026-12-21 核定：

1. 發布只驗證系統既有排班限制，通過即可正式發布；回應與文件明示沒有法規檢查。違反既有限制仍阻擋。
2. 不提供撤回。
3. 員工只讀本人最新發布版；新增必要端點與授權測試。既有草稿 viewer 權限只回報，不自行收緊。
4. 通知班表全部員工，含零班者；僅系統內通知、不補發。

前輪「政策未核准而正式發布固定回 409」及測試替換政策開關的前提已解除。本輪刪除政策阻擋及測試替換，直接用真實 HTTP 驗證發布成功。不是核准工時、休息或勞動法規檢查已完成。

## API 與回應

| 方法 | 路徑 | 行為 |
| --- | --- | --- |
| GET | `/api/publications/{week_start}/draft?source=workspace` | manager 讀已保存可行候選、修訂值、最新發布版號與限制。 |
| GET | 同上，`source=saved` | 明確讀既有 schedules，不猜測與工作區哪份是正式來源。 |
| POST | `/api/publications/{week_start}` | manager 正式發布，提交 source、revision、expected_version。 |
| GET | `/api/publications/{week_start}` | manager 查版本清單，新到舊，含收件狀態。 |
| GET | `/api/publications/{week_start}/versions/{version}` | manager 查不可變完整快照與收件狀態。 |
| GET | `/api/publications/{week_start}/mine` | 啟用且明確連結的員工讀指定週最新發布版，僅本人班次。 |
| GET | `/api/notifications` | 查本人系統內通知，不含班表內容。 |
| PUT | `/api/notifications/{notification_id}/read` | 本人確認收到，保留首次 UTC 時間。 |

發布格式：`{"source":"workspace","revision":"候選回傳的 64 位十六進位修訂值","expected_version":0}`。source 必填，首次版號 0；不接受員工清單、通知管道或前端聲稱檢查通過。修訂值僅用於內容比對。

候選、發布成功、管理者版本查詢與本人查詢均回 `limitations`：僅檢查既有排班限制；**工時、休息、勞動法規、請假與假日檢查未提供**；僅系統內通知，不傳送簡訊、Email 或推播。沒有為法規未檢查而固定回 409。

本人端點回 `week_start`、`version`、`published_at`、`code`、`shifts`（只有本人指派的 id／date）、`types`（保存的班別名稱／時段／色彩）與 `limitations`。不回其他員工、worker_ids、需求人數、完整 payload／result、收件人、發布操作者或內容修訂值。零班回空 shifts；指定週未發布或最新版不含本人回 404，不退回舊版。不接受指定員工或歷史版號。已連結的 manager 也依本人員工識別讀取。

week_start 沿用報班的明確七日區間，不強制星期一或猜測下週／業務時區。舊 schedules 不含班別時段／色彩，types 回空陣列，不拼接其他草稿。

## 既有限制、版本與通知

- 發布直接驗證保存指派：結果須 feasible、班次完整覆蓋、人數符合需求、員工編號有效且可用、可上時段、同日最多一班、每週班數上限、指定七日範圍與不重複指派；違反回 409，不寫版本或通知。不重新求解替換管理者已檢視的內容。
- 同一 SQLite BEGIN IMMEDIATE 交易內取得候選、檢查修訂與前版號、建立版本與收件紀錄；收件寫入失敗時整筆回復。
- 指定週連續版號；expected_version＋revision＋source 識別重送。成功舊請求即使草稿已改仍回原版，不重通知；最新版本內容相同亦不新增。草稿／版號衝突回 409。
- 快照保留原 payload／result、班別與員工編號／姓名，不含電話、Email、密碼或聯絡人。草稿、員工姓名變動不改舊快照。不提供撤回、刪除或員工歷史內容端點。
- 收件人為候選 workers 全員，含零班者。發布當下 active 員工且明確連結存在的 active 帳號者建立 recorded 系統內通知，其餘 unavailable；不建立假帳號、不事後補發、不傳送外部訊息。
- 通知查詢同時核對原收件帳號與目前員工編號；帳號改連不能讀原員工通知。本人班表依目前啟用連結與最新版中的員工編號投影，不以通知是否補發為前提。
- GET 不自動標記收到。read_at 是本人確認收到通知，不表示已讀班表、同意或簽署；跨員工確認回 404。
- 沿用登入、CSRF、同來源、中文 error、128 KiB 輸入上限及寫入每 IP 每分鐘 60 次限制；未登入 401，未連結／停用連結 403，停用帳號沿用 401，格式錯誤 422。

## 既有草稿權限回報

`GET /api/workspace` 與 `GET /api/schedules/latest` 仍允許所有登入者（含 viewer）讀共用草稿／最新產生班表，可能含他人班次；前端也仍使用既有流程。依本人指示，本輪不修改這些 API 的權限。新增 mine 已隔離本人資料，**整個系統仍未達員工全面資料隔離**；若要全面隔離，需要另行核定草稿端點與畫面流程的收緊範圍。

## 模組、資料與規範

publications.py 擁有版本、收件紀錄、快照、修訂、重送及本人投影；僅讀 staff／workspace／schedules，不修改求解器、報班或帳號。publications_http.py 處理 HTTP、角色與交易，同步 SQLite 工作在框架執行緒執行；本人識別沿用 availability.own_code，再核對員工與連結啟用狀態。

沿用 auth.database 的可重跑 CREATE TABLE IF NOT EXISTS、新增的 publications／publication_recipients 與索引；本輪沒有 schema 變更。demo.reset 清除兩表。沒有 PostgreSQL migration、部署或依賴變更。

已讀 README、進度、任務紀錄、快照架構原則／分層／模組、程式原則／Python 指引及 portfolio-management。沒有 Ruff／mypy／Import Linter，未宣稱執行。

## 驗證

使用既有 Python 3.12 虛擬環境，不安裝套件。工作目錄 backend：

- `python -m pytest tests/test_publications.py tests/test_api_contract.py -q --tb=short`：新增本人隔離與真實發布驗證後 24 passed，2 項既有套件棄用警告；後續補同日重複指派案例的結果見下方最終紀錄。
- `python -m pytest -q --tb=short`：161 passed、2 failed、2 項既有警告。失敗是 test_initialization 的兩項 PostgreSQL 測試缺 DATABASE_URL，實際 Migration／交易未驗證。執行時間點在最後補同日指派案例與測試斷言之前，未冒稱最終完整回歸。
- 覆蓋真實發布、非法指派拒絕且零寫入、修訂／版本衝突、重送去重、八次並行單版、原子失敗回復、週隔離、完整路由及回應契約；本人班次隔離、草稿隔離、新版取代、零班仍通知、不退回舊版、未登入／未連結／停用／帳號改連與禁止歷史快照。
- 未執行前端、瀏覽器、外部通知、遠端 CI、部署或人工驗收；尚未串接畫面。

最終補驗：`python -m pytest tests/test_publications.py tests/test_api_contract.py -q --tb=short` 為 **25 passed、2 項既有警告**，含每日最多一班的直接發布阻擋與零寫入。`node scripts/check-standard.mjs` 與 `node workspace-packages/engineering-standard/scripts/check.mjs` 均通過（0.3.0）；僅代表規範引用／內容與格式一致。`git diff --check` 通過。

## 歷史與全域交接

前輪初始實作：新增功能與契約 23 passed，相關回歸 94 passed；完整後端 160 passed、2 failed（缺 DATABASE_URL），當時成功測試隔離政策開關，正式發布固定回 409。派工者另記 162 項通過，屬前輪驗證，不能當成本輪結果。

Portal 原有唯一 SHIFT-S030，沒有另編號。唯讀核對共用 state.json 仍為「尚未開始」，該 Portal 工作目錄有大量未提交內容且超出本工作樹可寫範圍；本輪未直接覆寫共用工作目錄。交接者應於允許的 Portal 工作樹同步 SHIFT-S030 為「待 Code Review」，摘要指向本文件、保留 PostgreSQL 環境失敗及既有草稿授權限制，再執行 `node workspace-management/scripts/progress.mjs` 與 `--check`。未宣稱全域索引已同步。
