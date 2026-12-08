<!-- SHIFT-S007：以下逐字保留原 README；內容為歷史紀錄，啟動方式與目前限制請以根目錄 README 為準。原文相對路徑以 Repo 根目錄為基準。 -->

# shiftflow

## SHIFT-S006 本機啟動（STD-S008）

使用已安裝鎖定套件的既有 Python venv；先啟用該環境，再從 Repo 根目錄執行：

```sh
cp backend/.env.example backend/.env
# 編輯 backend/.env 的 APP_PORT，再啟動
python backend/scripts/serve.py
```

`APP_PORT` 預設為 **8110**；沒有環境檔也可啟動。程序環境變數優先於 `backend/.env`，例如 `APP_PORT=9234 python backend/scripts/serve.py`，供 Infrastructure local:up 傳入。環境檔的 APP_PORT 支援整數、單／雙引號、行尾註解及 `export`；不執行 shell 展開。空值、非整數或超出 1–65535 會明確失敗。此讀取器僅讀 APP_PORT；DATABASE_URL 仍依既有方式由程序環境提供。

服務僅綁定 `127.0.0.1`，登入、文件與 OpenAPI 分別為目前來源的 `/login`、`/docs`、`/openapi.json`。可執行 `(cd backend && python -m app.local_config)` 取得實際 base URL。Origin 僅接受設定埠號的 `http://127.0.0.1`／`http://localhost`，且必須與請求來源完全相同；原有 CSRF token 保留。啟動後修改 APP_PORT 必須重啟。前後端同一入口，不使用 API_PORT。

驗收腳本未指定 `SHIFTFLOW_BASE_URL` 時，透過同一 Python 設定模組從 APP_PORT 推算；優先使用已啟用的 `VIRTUAL_ENV`，其次 `backend/.venv`，最後 PATH 的 `python3`。明確指定 SHIFTFLOW_BASE_URL 可指向獨立測試服務。Postman 的 baseUrl 與 HTTP 用戶端變數亦請使用設定模組輸出的 URL，不另存埠號。`.env`／`.env.local` 受 Git 忽略，不提交。

Dockerfile 同樣使用此啟動程式，需以環境傳入 APP_PORT；維持本機 loopback 綁定，不提供容器埠映射或公開部署保證。


本專案用途與 Agent 協作開發紀錄見 docs/ai/SHIFT-S002.md。既有私人 Repository、任務編號與 spikes 試作保留；產品尚未完成。

目前採用方向：FastAPI 0.165.1、SQLAlchemy 2.1.10、OR-Tools 9.15.6755、Alembic 1.20.1、psycopg 3.3.9、Python 3.12.8、PostgreSQL 18.3。實際初始化位於 backend/；[決策及驗證](docs/adr/framework-initialization.md)列出成功項目與限制。舊候選說明屬歷史，已由本次人工指定取代。

操作方式見 backend/README.md；開發前先閱讀 AGENTS.md，涉及官方框架 API 時主動讀取附帶的 Agent Skills 與版本文件。

SHIFT-S003 已新增可執行的 [本機排班 CLI](backend/README.md)：輸入合成需求後使用真實 OR-Tools 產生班表，不依賴 HTTP 或 DB。正式介面、保存及完整排班規則仍待接續，不列為完整 MVP。


## SHIFT-S003 Vue 排班工作台（2026-12-06）

本輪將既有 OR-Tools 核心接上 Vue 3.5.47 操作頁及同來源 POST /api/schedules/solve；不依賴產品資料庫。先在 frontend 執行 npm ci，再在 backend 的既有 Python 隔離環境執行 `python scripts/serve.py`，開啟 http://127.0.0.1:8110/，無須帳號。每行輸入班別識別、日期、需求人數，以及人員識別、班數上限、可用班別；按「產生班表」查看實際求解結果。可行時按「保存排班需求」，重新整理後按「載入已保存需求」重新求解。修改需求會清除過期結果；無解或非法輸入不能保存班表。

需求存在此來源瀏覽器 localStorage，不是 PostgreSQL 正式班表。前端 Vue 由鎖定本機 npm 套件提供，無外部 CDN。API 拒絕超過 128 KiB 或跨來源輸入，求解限時沿用兩秒；僅綁定 loopback 使用，不提供公開服務或正式多人權限。

實際驗證：14 項求解核心／HTTP／頁面測試通過（既有 telemetry 與 httpx 棄用提醒仍在）；真實 Chromium 桌面 1440×1000／手機 390×844 各一條操作通過，涵蓋求解、保存重載、修改後清除結果、無解及錯誤提示、無水平溢出。Postman 初始化成功；目前 CLI 無 status 子命令，組織契約／消費者關係未核對。契約見 backend/contracts/openapi.json，可重跑請求見 postman/collections/scheduling。首次 8013 啟動受既有服務占用，改用 8015，不停止其他程序。

尚缺：人工調班驗證、PostgreSQL 正式保存、登入權限、工時／休息／公平性／法規與效能量測；人工驗收、合併及部署未執行。下一步在既有任務補上人工調整及限制重新驗證，再接資料庫保存。

## SHIFT-S004 本機人工驗收

在 Repo 根目錄，以已啟用且備有既有套件的 Python 隔離環境執行一行啟動指令：

```sh
(cd backend && python scripts/serve.py)
```

建立帳號（同一環境；互動式輸入自己的帳號、角色及兩次不回顯密碼）：

```sh
(cd backend && python -m app.account_cli)
```

角色輸入 `manager`（排班管理者）或 `viewer`（檢視者）。密碼至少 12 字元，無預設帳密。自動化可加 `--password-stdin`，標準輸入依序提供帳號、角色、密碼及確認密碼各一行；不要將真實密碼放入命令列、檔案或 shell 歷史。重複帳號明確失敗；帳號去除前後空白並忽略大小寫。

測試用示範帳號（一次建立 `manager@test.com` 排班管理者與 `viewer@test.com` 檢視者，已存在則略過，可重複執行）：

```sh
(cd backend && SHIFTFLOW_DEMO_PASSWORD='自訂測試密碼' python -m app.account_cli --seed-demo)
```

未設定 `SHIFTFLOW_DEMO_PASSWORD` 時改為互動輸入兩次。程式與 Repo 不保存任何密碼；示範帳號僅供本機測試，不可用於正式環境。

1. 建立自己設定的管理者與檢視者帳號，開啟 http://127.0.0.1:8110/login；未登入開啟首頁應導向登入。
2. 輸入錯誤密碼確認通用錯誤；同一「帳號＋IP」在 60 秒固定視窗內五次失敗後暫停重試；其他帳號不受影響。同一 IP 另有每分鐘 20 次失敗上限。429 提示剩餘秒數並提供 Retry-After；鎖定中重試不延長期限。
3. 管理者產生班表、保存需求；重新整理並載入需求再求解，確認既有操作可用。
4. 登出後重新存取首頁應回登入；以檢視者登入，只能看管理者最近保存的結果，不能求解或保存。
5. 重啟 uvicorn，確認帳號及最近保存結果仍在；關閉服務不會刪除帳號。

帳號、工作階段及最近保存的需求／結果存在 `backend/local-data/auth.sqlite3`，目錄受 Git 忽略，資料檔權限為 0600。SQLite 提供交易、唯一帳號與程序間鎖定，適合此不依賴產品 PostgreSQL 的單機流程，不需新增依賴。密碼使用隨機 salt 的 scrypt；資料庫只存工作階段 token 的 SHA-256。Cookie 為 HttpOnly／SameSite=Strict，HTTPS 時加 Secure；工作階段八小時到期，登出即撤銷。寫入需同來源與工作階段 CSRF token；登入限定 JSON。僅綁定本機 HTTP，不作公開部署。

管理者保存時，伺服器會重新驗證求解並保存最近一份可行結果供所有已登入角色讀取；原瀏覽器 localStorage 保留需求載入操作。此為本機共同工作台，尚非多租戶資料隔離或正式排班歷程。以上取代歷史段落的「無須帳號」。

## SHIFT-S005 週班表介面

選單包含「週班表、員工、班別、需求」。管理者可依空狀態提示建立資料，或在空白週班表按「載入示範資料」，再按「產生班表」查看 12 人週班表。摘要與人力不足說明集中在週班表；舊 `#dashboard` 網址會導向週班表。

員工、班別（含顏色）、需求與週起始日修改後約 0.8 秒自動儲存到伺服器 SQLite，不必先產生班表。頂端顯示「已儲存／儲存中…／儲存失敗，重試」；失敗時保留畫面資料，可按「重試儲存」，有未儲存修改時離開或登出會提示。重新整理、換瀏覽器或登入另一個帳號會讀到共用工作區；檢視者唯讀，能看到相同結果、色彩與圖例。修改工作資料會清除過期結果，請回週班表重新產生；產生結果會自動儲存，無須另按保存。

示範資料會取代目前工作資料，有資料時會先確認。首次伺服器尚未建立工作區，而目前瀏覽器有舊 `shiftflow-workspace-v2` 時，會詢問是否匯入；未同意不會自動覆蓋。localStorage 不再是工作資料來源，外觀偏好仍留在瀏覽器。所有登入者共用一份工作區，同時編輯以最後完成的寫入為準；這仍是本機示範，未提供多租戶隔離、版本歷程或多人衝突合併。

工作區 API：`GET /api/workspace` 供登入者讀取；管理者以 `PUT /api/workspace` 傳送 `{workspace, generate?: boolean}`，預設保存草稿，`generate: true` 由伺服器求解並一併保存結果。兩者回傳 `{workspace, result}`；尚未建立時皆為 null。沿用 CSRF、同來源與 128 KiB 限制，最多 100 位員工、14 種班別及 98 筆當週需求。資料位於既有帳號 SQLite 的新 workspace 資料表，啟動存取時自動建立，既有 schedules 保留。

瀏覽器驗收使用獨立測試服務與資料庫，因腳本會重設工作區：設定 `SHIFTFLOW_ACCEPT_RESET=1`、`SHIFTFLOW_BASE_URL`、`SHIFTFLOW_TEST_USERNAME`／`SHIFTFLOW_TEST_PASSWORD`（manager）與 `SHIFTFLOW_VIEWER_USERNAME`／`SHIFTFLOW_VIEWER_PASSWORD` 後執行 `node frontend/acceptance/scheduling.mjs`。可用 `PLAYWRIGHT_MODULE` 指向既有 Playwright 模組，`SHIFTFLOW_CHROMIUM_EXECUTABLE` 指向既有 Chromium 執行檔；帳密由程序環境提供，不寫入 Repo。腳本涵蓋桌機／平板／手機的空狀態、示範、產生、自動儲存、重新載入、檢視者同色、無解引導與水平溢出。


## 本機 API 文件

啟動後開啟 http://127.0.0.1:8110/docs，Swagger UI 5.36.0 使用 Repo 內靜態檔，無須 CDN。規格位於 [backend/contracts/openapi.json](backend/contracts/openapi.json)，亦可透過 http://127.0.0.1:8110/openapi.json 讀取；相對伺服器網址 `/` 讓 Try it out 呼叫目前來源。排班操作仍須先登入管理者並提供 X-CSRF-Token。

正式環境須在啟動程序設定 `SHIFTFLOW_ENV=production`，此時 `/docs`、`/openapi.json` 與 Swagger 靜態路由均回 404；`/redoc` 一律停用。授權文件見 backend/static/swagger-ui/LICENSE 與 NOTICE；不包含 source map。
