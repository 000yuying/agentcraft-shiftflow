# ShiftFlow 門市排班系統 使用說明

ShiftFlow 是一個在「自己電腦本機」使用的排班工具，給餐飲、零售等多班制門市的排班管理者與店員使用。

它可以幫你：

- 記下每位員工哪幾天能上班、能上哪些班，以及一週最多排幾班。
- 設定每天每個班別需要幾個人。
- 按一下就自動排出一週班表；排不出來時，告訴你該從哪裡調整。
- 自動儲存你的修改，下次登入還在。
- 讓管理者負責排班、讓店員只能查看班表。

> **重要原則：** ShiftFlow 只在你的電腦上執行，只接受本機連線，目前沒有放上網路。
> 它只依你填的條件排班，**不會**計算實際工時、休息時間、公平性，也**不會**檢查勞動法規。
> 排出來的班表仍要由你確認後再公布。

---

## 為什麼做這個

一家門市有十幾位員工，有人只能上早班，有人週三不行，有人一週最多排三班。
店長每週要把這些條件和「週末晚班要四個人」之類的需求一起排，很容易漏看。
只要有人請假或需求改了，整張表又要重新核對一次。
ShiftFlow 把這些條件交給求解器（自動找出符合所有條件排法的程式）檢查，幫你快速得到一份可行的班表。

---

## 畫面

![週班表](docs/images/schedule.png)

---

## 一、第一次啟動要怎麼設定？

開始前，請先確認電腦已經裝好：

| 工具 | 用途 |
| --- | --- |
| Python 3.12 | 執行排班系統本身（網站後端與排班求解） |
| Node.js 22 與 npm | 下載畫面需要的前端套件 |
| Git | 取得與管理程式碼 |

以下指令都在 ShiftFlow 資料夾（Repo 根目錄，也就是專案程式資料夾的最上層）執行。

### 1. 建立 Python 隔離環境並安裝套件

隔離環境（venv）是只給這個專案用的 Python 套件空間，不會影響電腦上其他程式。

```sh
python3 -m venv backend/.venv
source backend/.venv/bin/activate
python -m pip install -r backend/requirements.lock.txt
```

最後看到 `Successfully installed ...`，而且沒有 `ERROR` 字樣，就代表成功。
之後每次開新的終端機，都要先執行 `source backend/.venv/bin/activate` 啟用環境。

### 2. 安裝畫面套件並建立設定檔

```sh
npm --prefix frontend ci
cp backend/.env.example backend/.env
```

看到 `added ... packages`，而且沒有 `npm error` 字樣，就代表套件安裝成功。
複製設定檔的指令成功時不會顯示任何訊息。

### 3. 建立你自己的登入帳號

系統沒有預設帳號密碼，請自己建立：

```sh
(cd backend && python -m app.account_cli)
```

依序輸入帳號、角色和兩次密碼：

- 角色輸入 `manager`（排班管理者，可以編輯與排班）或 `viewer`（檢視者，只能看）。
- 密碼至少 12 個字元，輸入時畫面不會顯示。

看到 `帳號已建立。` 就代表成功。
**千萬不要把密碼交給 AI Agent（會自己寫程式的 AI 助手），也不要把 `backend/.env` 或資料庫檔推上 Git。**

（選用）如果要一次建立測試用的示範帳號，改執行 `(cd backend && python -m app.account_cli --seed-demo)`。
它會建立 `manager@test.com`（管理者）與 `viewer@test.com`（檢視者）兩個帳號。
密碼由環境變數 `SHIFTFLOW_DEMO_PASSWORD` 提供；沒設定時會請你在終端機輸入兩次。
看到 `已建立 manager@test.com（manager）。` 就代表成功；帳號已存在時會顯示「略過」，不會覆蓋。

### 4. 啟動網站

```sh
python backend/scripts/serve.py
```

看到 `Uvicorn running on http://127.0.0.1:8110 (Press CTRL+C to quit)`，就代表網站已經啟動。
打開瀏覽器連到 <http://127.0.0.1:8110/login>，會看到登入頁；還沒登入就打開首頁，也會被帶回登入頁。
要關閉網站時，在終端機按 `Ctrl+C`。

### 本機設定與安全限制

- **只允許本機連線：** 網站只在 `127.0.0.1`（你自己的電腦）上開啟，別台電腦連不進來。
- **換埠號：** 埠號是網址冒號後面的數字，預設是 `8110`。要換的話改 `backend/.env` 的 `APP_PORT`，再重新啟動。
- **臨時換埠號：** 也可以在啟動時直接指定，例如 `APP_PORT=9234 python backend/scripts/serve.py`，這樣會優先於設定檔。
- **查詢實際網址：** 不確定目前用哪個埠號時，執行 `(cd backend && python -m app.local_config)`，會印出網址。
- **資料存在哪裡：** 帳號、登入狀態與排班資料存在本機的 SQLite 資料庫（一個存成單一檔案的小型資料庫），會自動建立，不需要另外安裝資料庫。這個檔案已被 Git 忽略，不會被推上去。

---

## 二、日常怎麼操作？（常見情境）

登入後，左側選單有四頁：「週班表」「員工」「班別」「需求」。

### 1. 第一次試用：載入示範資料

在空白的週班表按「載入示範資料」，系統會放入一組虛構的員工、班別與需求。
接著按「產生班表」，就能看到排好的一週班表。

- 如果你已經有資料，系統會先跳出確認視窗，因為示範資料會**取代**目前的員工、班別與需求。
- 只有管理者可以載入示範資料。

### 2. 建立員工、班別與人力需求

依序到三個頁面填資料：

1. **班別：** 新增班別名稱、時段與顯示顏色（例如早班、晚班）。
2. **員工：** 新增員工，勾選可上班的星期、可上的班別，並填「每週最多班數」。
3. **需求：** 在表格中填每天每個班別需要幾個人。

修改後約 0.8 秒會自動儲存，畫面會顯示「已儲存」。

- **儲存失敗時：** 畫面會提示你重試，資料不會默默遺失。
- **還沒存好就要離開：** 瀏覽器會先提醒你有未儲存的修改。
- **系統會擋下的情況：** 名稱重複或空白、數量超出範圍、日期格式不對，或員工勾選了不存在的班別。

### 3. 產生一週班表

到「週班表」按「產生班表」，系統會依你填的條件排班，結果自動儲存。
每位員工一天最多排一班，也不會超過他的每週上限。

排班結果有三種：

| 結果 | 代表什麼 | 你可以怎麼做 |
| --- | --- | --- |
| 排出班表 | 所有條件都能滿足 | 檢查後即可使用 |
| 排不出班表 | 已確認目前條件不可能同時滿足 | 到員工頁放寬可上班時段或每週班數，或到需求頁減少人數 |
| 時間內沒排出來 | 系統在 2 秒內沒找到結果，不代表一定排不出來 | 再試一次，或減少需求 |

排不出來時，系統**不會**給你一張「只排一半」的班表，以免誤用。
週班表會標出人力不足的時段，給你調整的方向，但目前不會逐條列出是哪個條件衝突。

### 4. 讓店員查看班表

用 `viewer`（檢視者）帳號登入，就能看到管理者最近產生的班表，顏色與圖例都一樣。

- **系統會擋下的情況：** 檢視者不能修改資料，也不能產生班表；就算直接呼叫 API（程式之間溝通的介面），也會被拒絕。
- 所有登入的人共用同一份資料。兩位管理者同時修改時，以最後存進去的為準。

### 5. 登入被暫停了

為了防止有人亂猜密碼，系統有這些限制：

- 同一個帳號、同一台電腦在 60 秒內輸錯 5 次，就會暫停登入。
- 同一台電腦每分鐘最多輸錯 20 次。
- 暫停時畫面會告訴你要等幾秒；等待期間再試，不會延長暫停時間。

登入後 8 小時會自動登出；按「登出」也會立即失效。

### 6. 查看 API 文件

啟動後打開 <http://127.0.0.1:8110/docs>，可以看到 Swagger UI（自動產生的 API 說明頁），列出每個 API 的用途與格式。
文件需要的檔案都放在 Repo 內，不需要連外網。
正式環境（啟動時設定 `SHIFTFLOW_ENV=production`）會關閉這個頁面。

SHIFT-S030 已提供班表版本、正式發布及系統內通知後端，尚未串接畫面。發布前僅驗證系統既有排班限制，違反時擋下；**沒有工時、休息、勞動法規、請假與假日檢查**，API 回應以 `limitations` 明示。發布不可撤回；通知班表全部員工（含零班者），只建立系統內通知，未連結／停用者記錄不可通知，事後不補發，不傳送簡訊、Email 或推播。

已啟用且明確連結員工的帳號，可用 `GET /api/publications/{week_start}/mine` 讀指定週最新發布版的本人班次，不能透過此端點讀他人班次或歷史版。**既有 `/api/workspace` 與 `/api/schedules/latest` 仍允許 viewer 讀共用草稿／最新產生班表**；依本人指示僅回報、未收緊，因此整個系統尚未達到員工資料全面隔離。API、驗證及限制見 [SHIFT-S030](docs/ai/SHIFT-S030.md)。

排班管理者可用 `GET /api/schedules/rest-interval-check` 查詢兩班間隔不足 11 小時的班次（只警示、不擋發布，未處理法規例外，請人工確認）。規則與限制見 [SHIFT-S046](docs/ai/SHIFT-S046.md)。

---

### 7. 公開示範模式（部署用）

公開示範站（例如 `https://shiftflow.<網域>`）用環境變數開啟，本機開發不需要設定：

| 變數 | 說明 |
|---|---|
| `SHIFTFLOW_DEMO_MODE=true` | 開啟示範模式；登入頁顯示「排班管理者」「檢視者」兩張示範帳號卡，按「帶入」即可登入，每頁頂端顯示示範提示 |
| `SHIFTFLOW_DEMO_PASSWORD` | 示範帳號共用密碼（至少 12 字元）；會公開顯示在登入頁，不可與任何真實密碼相同 |
| `SHIFTFLOW_DEMO_RESET_MINUTES` | 只用於提示文字，預設 60（1～1440） |
| `TRUSTED_PROXIES` | cloudflared 的 IP 或子網段（逗號分隔）；設定後登入與寫入限流才會依真實訪客 IP 計算。無效值或 `*` 會讓程式拒絕啟動 |
| `SHIFTFLOW_PUBLIC_URL` | 對外網址；經 Tunnel 時用來核對瀏覽器的 Origin，並讓登入 Cookie 加上 Secure |

重置指令（由主機排程每小時執行）：`python -m app.account_cli --demo-reset`。它會清除所有帳號、登入紀錄、工作區與已保存班表，重建兩個示範帳號，放入與「載入示範資料」相同的 12 人／3 班資料並先排好班；示範模式未開啟或密碼不合格時拒絕執行。示範模式關閉時 `GET /api/demo` 一律回 404。

寫入 API（保存工作區、求解、保存班表）同一訪客 IP 每分鐘最多 60 次，超過回 429。

映像從 Repo 根目錄建置（`docker build .`），帳號與班表存在容器的 `/data/auth.sqlite3`，請掛 volume 保存。合併到 develop／main 後 GitHub Actions 會把映像推到 GHCR；合併到 develop 後自動部署到示範／測試站（dev）；正式站（prod）由本人在 Actions 手動觸發，主機端設定見 Infrastructure。

## 三、目前狀態與限制

- 只在自己的電腦使用，還沒有正式部署；Docker（把程式連同執行環境打包的工具）對外服務也還沒驗證。
- 所有登入的人共用一份資料，沒有分店隔離、修改歷史或衝突合併。
- 排班只考慮「可上班的星期與班別」「每週最多班數」「每天最多一班」「每班需求人數」。
- 還沒有處理：實際工時、跨日休息、技能、公平性、勞動法規，以及手動調班後的重新檢查。
- 正式班表還沒接上 PostgreSQL（另一種適合多人使用的資料庫）；效能量測與完整的瀏覽器自動測試也還沒完成。
- 週班表與四頁操作流程已於 2026-12-08 由本人親自驗收；最新進度見 [docs/progress.md](docs/progress.md)。

---

## 四、給開發者：技術組成與設計重點

### 技術組成

| 用途 | 使用技術 |
| --- | --- |
| 網站後端 | Python 3.12、FastAPI、Pydantic、Uvicorn |
| 排班求解 | Google OR-Tools CP-SAT（限制式求解器） |
| 帳號與工作資料 | SQLite |
| PostgreSQL 初始化與就緒檢查 | SQLAlchemy、psycopg、Alembic |
| 畫面 | Vue 3，由後端直接提供檔案，不需前端建置 |
| 測試 | pytest、HTTPX、Node.js 內建測試、Playwright 驗收腳本、Postman 請求集合 |
| 自動檢查 | GitHub Actions（前後端測試、PostgreSQL Migration、Docker 建置、工程規範） |

### 設計重點

| 要解決的問題 | 做法 | 相關檔案 |
| --- | --- | --- |
| 排班條件很多，人工容易漏看 | 把人力需求、可上班別、每週上限、每日最多一班寫成求解條件；最多算 2 秒，並分清楚「無解」與「時間內沒找到」 | [`scheduling.py`](backend/app/scheduling.py) |
| 不一致的資料不該進入排班 | 用 Pydantic 檢查日期、數量上限、名稱重複與班別引用，再轉成求解器的輸入 | [`workspace.py`](backend/app/workspace.py) |
| 修改後忘記存檔 | 停止輸入約 0.8 秒後自動儲存，失敗可重試，離開前提醒；產生班表時由伺服器求解並一起保存 | [`schedule-model.js`](frontend/schedule-model.js)、[`app.js`](frontend/app.js)、[`main.py`](backend/app/main.py) |
| 密碼被猜或外洩 | 密碼以加鹽的 scrypt 雜湊（不可逆的密碼轉換）保存；同帳號＋同來源 60 秒內錯 5 次暫停，同來源每分鐘最多錯 20 次 | [`auth.py`](backend/app/auth.py) |
| 別的網站冒用登入狀態送出修改 | 登入狀態放在 HttpOnly Cookie（網頁程式讀不到的登入憑證）；寫入時檢查角色、同來源與 CSRF token（防止跨站偽造請求的驗證碼）；輸入上限 128 KiB | [`auth_http.py`](backend/app/auth_http.py)、[`main.py`](backend/app/main.py) |
| API 文件和實際程式不一致 | 保存 OpenAPI 規格與 Postman 請求集合，並用測試雙向核對路由；Swagger UI 使用 Repo 內檔案，正式環境停用 | [`openapi.json`](backend/contracts/openapi.json)、[`test_api_contract.py`](backend/tests/test_api_contract.py)、[`scheduling`](postman/collections/scheduling) |

---

## 五、驗證與測試

先啟用 Python 隔離環境，再從 Repo 根目錄執行：

| 指令 | 檢查什麼 |
| --- | --- |
| `npm --prefix frontend test` | 前端資料模型、自動儲存流程與畫面規則 |
| `(cd backend && python -m pytest -q)` | 後端排班、登入、權限、API 契約；其中兩項需要 PostgreSQL（見下方） |
| `python spikes/test_solver.py` | 早期的獨立求解試作 |
| `node scripts/check-standard.mjs` | 共用工程規範引用是否為正確版本 |
| `node workspace-packages/engineering-standard/scripts/check.mjs` | 共用工程規範內容與格式 |

### 需要 PostgreSQL 的後端測試

完整後端測試中，有兩項會檢查 PostgreSQL 的 Migration（資料表結構更新）與交易。
執行前請準備一個**專用的開發資料庫**，在終端機設定環境變數 `DATABASE_URL`，再到 `backend` 執行 `alembic upgrade head`。
`backend/.env` 目前只會讀取 `APP_PORT`，不會讀取 `DATABASE_URL`，所以要在終端機設定。
沒有設定時，這兩項會因為找不到 `DATABASE_URL` 而失敗，其他測試不受影響。

### 瀏覽器驗收腳本

入口是 `node frontend/acceptance/scheduling.mjs`，會用真的瀏覽器走一遍操作流程。
前置條件：

- 另外安裝 Playwright 與 Chromium。
- 啟動一個**獨立的測試服務**，並設定 `SHIFTFLOW_ACCEPT_RESET=1`。
- 用環境變數提供一組管理者與一組檢視者的測試帳號密碼。

**這個腳本會重設工作資料**，請不要對日常使用的服務執行。
完整操作見[開發紀錄](docs/development-log.md#shift-s005-週班表介面)。
以上是重跑方式，不代表目前版本已全部驗收通過。

---

## 六、開發方式與詳細紀錄

本專案由 AI Agent 協作開發，每次修改都經過本人檢查程式與測試結果後才合併。

- 各階段的操作與驗收細節，以及前一版 README：[開發紀錄](docs/development-log.md)
- 每項任務的交接紀錄：[docs/ai/](docs/ai/)
- 專案進度：[docs/progress.md](docs/progress.md)
