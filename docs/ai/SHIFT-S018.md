# SHIFT-S018：員工報班（可上班時段）後端

供派工者審查與交接。更新：2026-12-20；分支：`feat/SHIFT-S018-availability-backend`。狀態：待 Code Review（業務規則受阻已解除）；本輪實作與驗證見下方補記，未 commit／push。

以下 2026-12-19 紀錄與 ticket 保留為歷史，原「受阻」及「尚未實作」不代表目前狀態。

## 範圍及既有依據

目標為員工保存與查詢下週每日早／中／晚可上班時段、顯示截止時間並拒絕逾期送出；員工只能修改本人，店長可查全店。只修改後端、測試及既有 OpenAPI 文件；不新增套件、不修改部署或既有測試判定。

已讀根目錄 AGENTS.md、README.md、docs/progress.md、backend/README.md、SHIFT-S036 任務紀錄、共用快照架構／分層／模組／程式設計／Python 及跨專案管理規範。backend 下未發現額外 AGENTS.md 或技能文件；Repo 無 `.codegraph/`。

- `backend/app/staff.py`：固定員工編號及明確的 `account_username` 連結；不可用姓名猜測本人。
- `backend/app/auth_http.py`：Cookie、來源、CSRF 與 manager／viewer 授權；目前 `/api/staff` 全部限 manager，報班不能直接放寬整份員工資料讀取。
- `backend/app/staff_http.py`：HTTP 邊界、中文 `error` 回應、128 KiB 輸入限制。
- `backend/tests/test_staff.py`：SQLite 真實交易、失敗快照、身分及停用測試慣例。
- `backend/contracts/openapi.json` 與 `backend/tests/test_api_contract.py`：手動維護 OpenAPI 3.1，雙向核對路由與模型。
- `docs/ai/SHIFT-S036.md`：既有系統為共用工作區，沒有店長所屬門市的授權關聯；職別不等於帳號權限。

## 工單留言：待本人確認

以下選項均為提案，尚未套用；停止依賴這些規則的實作，不預填正式契約。

```ticket
{"task":"SHIFT-S018","author":"工程","kind":"待人決定","text":"報班截止如何設定？亦需確認週起始日、業務時區及截止瞬間是否拒絕。不得採用執行主機時區或自行寫死截止日。","options":[{"label":"逐週明確設定","why":"指定目標週與含時區截止時間，未設定不開放，避免假定固定週期"},{"label":"固定週期設定","why":"設定時區、週起始日及截止星期與時間，自動計算下週"}],"recommend":1}
{"task":"SHIFT-S018","author":"工程","kind":"待人決定","text":"截止前能否修改已送出的整週報班？空清單是否表示整週無法上班？","options":[{"label":"截止前整週取代","why":"可修改；相同內容重送不重複新增；空清單表示整週無法上班"},{"label":"送出即鎖定","why":"相同內容可重送，異動需另訂流程；空清單表示整週無法上班"}],"recommend":1}
{"task":"SHIFT-S018","author":"工程","kind":"待人決定","text":"全店查詢缺少門市授權資料，請確認本次是否沿用單一工作區；職別店長不能直接視為 manager。","evidence":["file:docs/ai/SHIFT-S036.md","file:backend/app/auth_http.py"],"options":[{"label":"單一工作區","why":"manager 查全部報班；明確連結帳號的員工僅查改本人，未連結不得猜測身分"},{"label":"按門市隔離","why":"需先定義店長與門市授權關聯，不能依員工可上班門市推測"}],"recommend":1}
{"task":"SHIFT-S018","author":"工程","kind":"待人決定","text":"早中晚與既有可自訂班別如何關聯？是否只保存獨立報班資料，不自動覆寫舊 days/types 或求解條件？","options":[{"label":"獨立報班資料","why":"每日保存早中晚選擇；本次不接求解，避免誤把每日期限變成永久條件"},{"label":"與求解整合","why":"需先指定早中晚與自訂班別對照及新舊條件的優先規則"}],"recommend":1}
```

## 驗證與未執行項目

- `(cd backend && python3 -m pytest -q)`：退出碼 1，`No module named pytest`；測試未執行，沒有任何後端測試通過的宣稱。本工作樹無 `backend/.venv`；未安裝套件。PostgreSQL 也尚未取得專用測試資料庫設定。
- `node scripts/check-standard.mjs`：退出碼 0，工程規範引用 0.3.0 一致。
- `node workspace-packages/engineering-standard/scripts/check.mjs`：退出碼 0，內容與格式檢查通過。
- 新功能測試及 API 契約一致性：未執行，待規則確認與實作。恢復後須涵蓋登入／來源／CSRF、本人與他人、管理者查詢、未連結／停用帳號、非法週與班段、重複班段、空清單、重複送出、截止前／當下／截止後、跨週與時區、失敗交易回復及契約一致性；這是原需求驗收清單，沒有刪減測試範圍。
- 前端、瀏覽器、部署：未執行，本次未修改相關內容。

## 交接

本輪異動僅本文件及 `docs/progress.md`；API 清單：無新增。不得標為功能完成、待人工驗收或已發布。Portal 全域索引超出本工作樹可寫範圍，未同步，待派工者將本任務記為受阻並附本文件。恢復條件：本人回答上述規則，並提供可執行後端測試的既有 Python 環境；資料庫測試另需專用 DATABASE_URL。

## 2026-12-20 本人確認後實作

派工者轉達本人已定案，原四則待人決定均解除：

1. 店長每週明確設定目標週與含時區的截止時間；未設定不開放。
2. 截止前可修改並整週覆蓋；相同內容重送不新增；空清單代表整週無法上班；截止當下及之後拒絕。
3. 沿用單一工作區；manager 查全部，員工僅查改本人，依 `account_username` 明確連結，不猜測未連結帳號的員工身分。
4. 報班獨立保存，不接排班求解，不改既有員工永久可上班條件。

沒有新增套件、修改部署設定或既有測試判定。沒有新增待人決定事項；尚待程式審查與人工驗收，不代表已完成或已發布。

### API 與使用方式

先依既有登入 API 取得 Cookie，寫入附 `X-CSRF-Token`，沿用來源檢查、128 KiB 上限與既有每 IP 每分鐘 60 次寫入限制。錯誤回傳 `{"error":"中文訊息"}`。

| 方法 | 路徑 | 用途／授權 |
| --- | --- | --- |
| GET | `/api/availability/{week_start}/window` | 登入者取得目標週、截止時間、目前是否開放 |
| PUT | `/api/availability/{week_start}/window` | manager 設定該週截止時間 |
| GET | `/api/availability/{week_start}/me` | 明確連結員工的登入者查本人 |
| PUT | `/api/availability/{week_start}/me` | 明確連結員工的登入者整週覆蓋本人 |
| GET | `/api/availability/{week_start}` | manager 查全部員工，含尚未送出者 |

`week_start` 必須為 `YYYY-MM-DD`，明確設定七日區間的第一天，包含當日及其後六天；不另寫死星期一、業務時區或自動推算下週。手機流程應使用店長指定的目標週，不能依主機時間猜測；本次沒有新增「目前目標週」自動選取 API。

例如店長 `PUT /api/availability/2026-12-21/window`：

```json
{"deadline":"2026-12-20T18:00:00+08:00"}
```

員工 `PUT /api/availability/2026-12-21/me`：

```json
{"slots":[{"date":"2026-12-21","period":"early"},{"date":"2026-12-27","period":"late"}]}
```

`early`／`mid`／`late` 分別為早／中／晚，每日每段僅一筆，一週最多 21 筆；不得重複、超出該週或夾帶員工編號。日期嚴格接受日期字串，截止必須為含時區的 ISO 時間字串，不接受數字時間戳或無時區時間。空清單送出後 `submitted=true`，未送出則 `submitted=false`，兩者 `slots` 都可為空。

本人回應含 `week_start`、`deadline`（未設定為 null）、`open`、`code`、`submitted`、`slots`；全店回應以 `items` 提供各員工編號與報班，不曝露員工聯絡資料。manager 若沒有連結員工，亦不能使用本人報班端點。重新設定期限會保留既有報班；可設定過去時間使窗口關閉。沒有額外寫死截止必須在目標週前幾天的門檻。

401 表示未登入／停用；403 表示權限不足、未連結、未開放或已截止；422 表示格式／週界線／重複時段錯誤；413 表示過大；429 沿用既有寫入限流並附 Retry-After。

### 模組與資料邊界

- `backend/app/availability.py`：報班輸入模型、明確身分、七日邊界、截止與讀寫。擁有 `availability_windows`（目標週唯一）與 `availabilities`（目標週＋員工唯一），不改 staff、工作區或求解資料。
- `backend/app/availability_http.py`：HTTP 輸入、角色、交易與中文錯誤。保存與店長設定均在 `BEGIN IMMEDIATE` 交易內；取得鎖後才檢查期限，避免等待鎖期間跨過截止仍寫入。
- `backend/app/auth.py`：沿用 SQLite 可重跑初始化，補上兩張表；不更動 PostgreSQL Migration。
- `backend/app/auth_http.py`：新增報班路徑登入保護、CSRF／同來源、no-store 與既有限流；不放寬 `/api/staff` 管理者限制。
- `backend/app/main.py`：註冊報班路由。
- `backend/app/demo.py`：既有示範重置同時清除新表，避免舊報班殘留。
- `backend/contracts/openapi.json`：五個操作、輸入與回應模型、授權與失敗狀態。
- `backend/tests/test_availability.py`：新功能、真實 SQLite、交易與契約回歸；既有測試檔不改動。
- `docs/ai/SHIFT-S018.md`、`docs/progress.md`：本輪紀錄與狀態。

以 `(week_start, code)` 主鍵及 canonical 排序保存，同樣內容（含不同順序）不新增、不更新資料；截止後即使相同內容亦拒絕。未送出不會新增空白報班。交易失敗關閉連線回復未提交寫入。資料庫故障沿用既有未攔截例外的 500 行為，不回傳底層例外給一般 HTTP 用戶。

### 本輪驗證

使用派工指定的 SHIFT-S037 既有 Python 虛擬環境，僅執行，未安裝或修改其套件。以下 `python` 指該環境的 Python；pytest 工作目錄為 `backend`。

- `python -m pytest tests/test_availability.py tests/test_api_contract.py -q`：**28 passed**，兩項既有套件棄用警告。
- 覆蓋：未登入、manager／viewer、未連結與不同員工隔離、停用帳號、CSRF／外部來源、查詢／保存／空清單／未送出、跨週／非法日期／最大日期溢位、21 筆上界／22 筆拒絕、錯誤班段／重複班段／額外欄位／損壞 JSON、含時區期限與無時區／數字時間戳拒絕、截止前微秒／當下／之後、關閉後重送不改舊資料、重新設定期限保留資料、並行八次同內容只保存一筆、SQLite 觸發器失敗回復、示範重置清除、限流／輸入上限、no-store、OpenAPI 雙向路由／完整輸入模型／回應欄位及操作引用。
- `python -m pytest -q --tb=line`：退出碼 1，**140 passed、3 failed**（另有兩項既有棄用警告）。未改判定或排除測試。兩項 `tests/test_initialization.py` 因未提供 `DATABASE_URL` 於前置設定失敗，實際 PostgreSQL Migration／交易驗證未執行；`tests/test_scheduling_http.py::test_ui_and_local_vue_available` 因本工作樹缺少 `frontend/node_modules/vue/dist/vue.esm-browser.prod.js` 失敗，資產驗證未完成。未安裝前端套件以免超出本次限制。
- `node scripts/check-standard.mjs`：退出碼 0，規範引用 0.3.0 一致。
- `node workspace-packages/engineering-standard/scripts/check.mjs`：退出碼 0，內容與格式通過。這兩項不代表全部架構或靜態分析通過。
- `git diff --check`：退出碼 0。

### 未做、風險與交接

不做前端、排班求解整合、多店隔離、通知、截止自動排程或自動推算下週。API 以明確目標週運作；前端需由其工單接上店長指定週與截止顯示。保留既有單一工作區最後寫入者覆蓋語意，沒有新增版本衝突 UI。

前端測試／瀏覽器／部署／遠端 CI／人工驗收均未執行；本次只做後端及契約，未 commit、push、合併或發布。Ruff／mypy／Import Linter 未導入，未執行。

Portal 全域索引未寫入：該共用工作目錄已有大量未提交內容，並非本任務獨立工作樹且超出可寫範圍。為保留他人修改，交由派工者在 Portal 任務分支同步 `SHIFT-S018`，建議索引狀態「部分完成／待後續驗收」，摘要「報班後端與 OpenAPI 已實作，待 Code Review；新增功能與契約 28 passed，完整回歸環境缺項詳本紀錄；未 commit／push」。同步後執行 `node workspace-management/scripts/progress.mjs` 與 `--check`；本輪沒有宣稱這兩個全域指令通過。

### 本輪工單留言

```ticket
{"task":"SHIFT-S018","author":"工程","kind":"證據","text":"依本人定案實作五個報班 API、SQLite 保存與 OpenAPI；截止前整週覆蓋、空清單、重送、本人權限及 manager 全體查詢均有測試。新增功能與契約 28 passed，待 Code Review，未 commit／push。","evidence":["file:backend/app/availability.py","file:backend/app/availability_http.py","file:backend/tests/test_availability.py","file:backend/contracts/openapi.json","file:docs/ai/SHIFT-S018.md"]}
{"task":"SHIFT-S018","author":"工程","kind":"疑慮","text":"完整後端回歸 140 passed、3 failed：兩項缺 DATABASE_URL，實際 PostgreSQL 驗證未執行；一項缺本工作樹 Vue 靜態檔。Portal 共用目錄有未提交內容且超出可寫範圍，全域同步待派工者。","evidence":["file:docs/ai/SHIFT-S018.md","file:docs/progress.md"]}
```

## 派工者驗收（2026-12-20）

- 臨時 PostgreSQL 18.3 容器：`alembic upgrade head` 後 `python -m pytest -q` 為 142 passed、1 failed。
- 失敗項為 `test_ui_and_local_vue_available`，本工作樹沒有 Vue 靜態檔；由 CI 安裝後執行。
- 報班資料存於既有的 SQLite；週起始日未限制為星期一，不同起始日的七日區間可能重疊，待本人確認是否要限制。
