# ShiftFlow｜門市排班系統

給餐飲、零售等多班制門市管理者使用，依員工可用時段與人力需求產生週班表的本機排班作品。

## 為什麼做這個

門市排班需要同時考慮員工哪天能上班、能上哪些班，以及每班需要幾個人。人工安排容易漏看條件，人員或需求異動後還得重新核對。本專案將這些條件交給求解器檢查，協助管理者產生可行班表；目前尚未處理工時公平性與勞動法規。

## 主要功能

- 排班條件管理：維護員工可用星期、可用班別、本週班數上限，以及各日各班的人力需求。
- 自動排班：依條件產生週班表，並區分可行、無解與時限內未找到結果。
- 週班表檢視：以班別色彩與圖例呈現安排，集中顯示人力不足的時段與調整提示。
- 工作區保存：修改後自動儲存草稿，產生班表時一併保存結果，重新登入可載入。
- 角色權限控管：管理者可編輯與產生班表，檢視者只能查閱共用工作區。
- API 文件：提供本機 Swagger UI，可檢視 OpenAPI 契約與操作介面。

## 技術棧

- 語言：Python 3.12、JavaScript、HTML、CSS。
- 後端框架與求解：FastAPI、Pydantic、Uvicorn、Google OR-Tools CP-SAT。
- 資料庫：SQLite 保存帳號、工作階段及共用工作區；SQLAlchemy、psycopg、Alembic 用於 PostgreSQL 初始化、Migration 與就緒檢查。
- 前端：Vue 3，由後端提供同來源靜態檔案。
- 測試：pytest、HTTPX、Node.js 內建測試工具、Playwright 瀏覽器驗收腳本、Postman 請求集合。
- CI：GitHub Actions，定義前後端測試、PostgreSQL Migration、Docker 建置與工程規範一致性檢查。

## 技術亮點

- **OR-Tools 限制式求解**：將人力需求、員工可用班別、班數上限及每日最多一班建成限制條件；求解上限為兩秒，明確區分無解與尚未找到可行解。（`backend/app/scheduling.py`）
- **Pydantic 工作區驗證**：檢查日期、數量上限、重複名稱與班別引用，將一週資料轉為求解器輸入，避免不一致資料進入求解流程。（`backend/app/workspace.py`）
- **自動儲存與 SQLite 持久化**：修改約 0.8 秒後儲存草稿，提供失敗重試與未儲存離頁提示；產生結果由伺服器求解後保存，供兩種角色讀取。（`frontend/schedule-model.js`、`frontend/app.js`、`backend/app/main.py`）
- **登入限流與密碼雜湊**：以 scrypt 保存密碼雜湊；同一帳號與來源 IP 在 60 秒內失敗五次後暫停登入，另設每 IP 每分鐘 20 次失敗上限，降低密碼猜測風險。（`backend/app/auth.py`）
- **工作階段、角色授權與請求防護**：工作階段使用 HttpOnly Cookie，寫入操作檢查角色、同來源及 CSRF token；排班與工作區輸入另設 128 KiB 上限。（`backend/app/auth_http.py`、`backend/app/main.py`）
- **可核對的 API 契約**：保存 OpenAPI 規格與 Postman 請求集合，並以測試核對路由與契約；Swagger UI 使用本地資產，正式環境設定會停用文件路由。（`backend/contracts/openapi.json`、`backend/tests/test_api_contract.py`、`postman/collections/scheduling`、`backend/app/main.py`）

## 畫面

截圖待補

![週班表](docs/images/schedule.png)

## 本機啟動

需要 Python 3.12、Node.js 22 與 npm。以下從 Repo 根目錄執行；已有 Python 隔離環境時可直接啟用並沿用。

```sh
python3 -m venv backend/.venv
source backend/.venv/bin/activate
python -m pip install -r backend/requirements.lock.txt
npm --prefix frontend ci
cp backend/.env.example backend/.env
```

互動式建立自己的帳號，角色選擇 `manager` 或 `viewer`；密碼至少 12 字元，輸入不回顯，無預設帳密。

```sh
(cd backend && python -m app.account_cli)
python backend/scripts/serve.py
```

開啟登入頁 <http://127.0.0.1:8110/login>；登入後首頁為 <http://127.0.0.1:8110/>，API 文件為 <http://127.0.0.1:8110/docs>。管理者可在空白週班表載入示範資料，再按「產生班表」。

`backend/.env.example` 與程式預設的 `APP_PORT` 均為 **8110**，可在 `backend/.env` 修改，重啟後生效。程序環境變數優先，例如 `APP_PORT=9234 python backend/scripts/serve.py`。前後端共用入口，僅監聽 `127.0.0.1`。可用 `(cd backend && python -m app.local_config)` 查詢實際網址。

本機排班流程使用自動建立的 SQLite，不需先啟動 PostgreSQL。若要驗證 PostgreSQL `/ready` 或執行完整後端測試，需另外準備 PostgreSQL，透過程序環境提供 `DATABASE_URL`，再於 `backend` 執行 `alembic upgrade head`。目前 `.env` 讀取器只讀 `APP_PORT`，不會載入 `DATABASE_URL`。勿提交環境檔或本機資料庫。

## 測試

啟用上述 Python 環境，從 Repo 根目錄執行：

```sh
# 完整後端測試：需先備妥 PostgreSQL 與程序環境 DATABASE_URL
(cd backend && python -m pytest -q)
# 前端模型、儲存流程與介面相關測試
npm --prefix frontend test
# 獨立求解試作
python spikes/test_solver.py
# 工程規範一致性
node scripts/check-standard.mjs
node workspace-packages/engineering-standard/scripts/check.mjs
```

瀏覽器驗收入口為 `node frontend/acceptance/scheduling.mjs`，需另備 Playwright、Chromium、獨立測試服務與測試帳號；腳本會重設工作區。環境變數與完整操作見[開發紀錄](docs/development-log.md#shift-s005-週班表介面)。上述指令是重跑方式，不代表目前版本已全數驗收通過。

## 專案狀態與限制

- 目前為私人 Repo 的本機展示作品，尚未正式部署；Docker 公開服務與埠映射尚未驗證。
- 所有登入者共用一份工作區，同時編輯以最後完成寫入為準；尚無多租戶隔離、版本歷程或衝突合併。
- 求解器尚未處理實際工時、跨日休息、技能、公平性及勞動法規，也未提供人工調班後的限制驗證。
- 人力不足提示供調整需求參考；無解或未確定時不輸出部分班表，也不提供逐條衝突原因診斷。
- 正式班表尚未接上 PostgreSQL，效能量測與完整瀏覽器旅程仍待完成；週班表與四頁流程已於 2026-12-08 由本人人工驗收。
- SHIFT-S003～S006 已於 2026-12-08 通過遠端 CI 並合併；歷次結果及限制見[開發紀錄](docs/development-log.md)與[專案進度](docs/progress.md)。

## 開發方式

本專案以 AI Agent 協作開發，每次變更經本人審查程式碼與測試結果後才合併；詳細任務紀錄見 [docs/](docs/ai/)，原 README 的操作與驗收紀錄保留於[開發紀錄](docs/development-log.md)。
