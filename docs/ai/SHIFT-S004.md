# SHIFT-S004：本機帳號登入

狀態：開發中。範圍為 SQLite 本機帳號、CLI、登入登出、角色授權與排班保護。
採用既有 FastAPI／Vue 與 Python 標準函式庫，不安裝套件；不提交、不合併、不發布。

契約：POST /api/auth/login 接受 JSON 帳號密碼；GET /api/auth/me 回傳角色及 CSRF token；POST /api/auth/logout 撤銷工作階段。受保護 API 未登入回傳 401、角色或 CSRF 不符 403、登入連續失敗 429。管理者可求解與保存，檢視者可 GET /api/schedules/latest 看最近結果。頁面未登入轉向 /login。

## 實作與取捨（2026-12-07）

分支 feat/SHIFT-S004-local-login；僅修改本 worktree，未 git add／commit／push。無新增套件。
帳號與工作階段由 app/auth.py 擁有，CLI 與 HTTP 邊界分開；求解核心維持不依賴登入。
SQLite 放受忽略 local-data，使用唯一鍵與交易防重複帳號；不引入產品 PostgreSQL 依賴。
scrypt 使用隨機 16 bytes salt、N=16384、r=8、p=1；密碼限制 12～1024 字元。
工作階段隨機 32 bytes、資料庫只存 SHA-256，八小時期限，登出撤銷；同來源／CSRF token 保護寫入，登入限定 JSON。
帳號及 IP 各五次失敗後暫停 60 秒，限流資料持久保存；不相信代理轉送 IP。
管理者保存前由伺服器重新求解，檢視者可看最近一份保存結果；目前共同工作台不做多租戶隔離。
HTTP loopback Cookie 不加 Secure（HTTPS 自動加入），HttpOnly／SameSite=Strict 始終開啟。

## 實際驗證

以使用者指定的既有隔離環境 bin/python 執行，以下 python 皆指該環境，未安裝套件。

- backend 目錄：`DATABASE_URL=postgresql+psycopg://postgres@127.0.0.1:5440/postgres python -m pytest -q --tb=line`：29 通過、1 失敗。新增 13 個測試案例全通過；原有斷言未修改，conftest 為排班 HTTP 測試建立真實管理者工作階段。失敗為既有 PostgreSQL Migration／交易測試，本機連線回報 Operation not permitted，無法確認該埠服務狀態。
- Repo 根目錄：`python spikes/test_solver.py`：3 通過。
- `python -m compileall -q backend/app`、`node --check frontend/app.js`：通過。
- `node scripts/check-standard.mjs`、`node workspace-packages/engineering-standard/scripts/check.mjs`：通過；僅代表規範一致性。
- `git diff --check`：通過。
- `npm --prefix frontend run build`：失敗，既有前端未定義 build script（直接提供 Vue 模組），未擅自加入假建置。
- `docker info --format '{{.ServerVersion}}'`：Docker socket 存取遭沙箱禁止。嘗試申請 PostgreSQL 測試／Docker 建置額外權限時，工具回報 approval request failed，未能執行容器建置。
- `postman status`：既有 CLI 不支援此子命令；已更新本機契約及求解請求的 Session／CSRF 變數，未執行 live collection 或雲端操作。
- 初次測試命令未提供 DATABASE_URL；另一次誤從根目錄執行測試出現 app import 錯誤。已修正至 backend 目錄重跑，以上最終結果保留真實失敗。

## 待人工驗收與交接

依 README「本機人工驗收」建立自己的帳號並啟動 8015，驗收管理者求解／保存、檢視者唯讀、錯誤登入、限流、登出與重啟持久性。
既有 frontend/acceptance/scheduling.mjs 保留原斷言，新增登入前置，以 SHIFTFLOW_TEST_USERNAME／SHIFTFLOW_TEST_PASSWORD 程序環境提供自行建立的合成測試管理者。真實 Chromium 桌面／手機流程本輪未執行。
派工者需在允許本機連線且有本專案 PostgreSQL Migration 的環境重跑完整 pytest；允許 Docker 且既有依賴可取得時重跑 backend Dockerfile 建置。本輪不宣稱完整測試／建置全部通過。
Portal 全域進度未修改：使用者明確限制僅本 worktree；請派工者將本紀錄索引同步至 workspace-management。人工核准、正式發布及合併未執行。

## 續作：示範帳號 seed（2026-12-07）

- 新增 `python -m app.account_cli --seed-demo`：建立 `manager@test.com`（manager）與 `viewer@test.com`（viewer），已存在則略過。密碼取自程序環境 `SHIFTFLOW_DEMO_PASSWORD`，未設定時互動輸入兩次；程式、測試與文件都不含真實密碼。
- 新增測試：重複執行不重建且可登入、短密碼拒絕。`backend` 目錄執行 `pytest -q tests/test_auth.py`：15 通過。
- 本機實測：以本人指定的測試密碼對 `backend/local-data/auth.sqlite3`（Git 忽略）執行 seed，首次建立、再次執行略過，皆符合預期。
