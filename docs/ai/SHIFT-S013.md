# SHIFT-S013：公開示範模式

> 狀態：實作完成，待 Code Review；日期：2026-12-13。
> 分支：feat/SHIFT-S013-public-demo；起點：origin/develop（b3ad846）。
> 背景：本人 2026-12-13 插單，比照 FlowERP（ERP-S011、ERP-S013）與 MiniMarket（MINI-S014）做成公開示範站。原派 Codex，因 Codex 用量上限未產生任何修改，改由 Claude 實作。
> 編號：SHIFT-S011（design tokens）、SHIFT-S012（product UX）已由其他未提交工作使用。

## 變更

- `backend/app/demo.py`：示範設定（`SHIFTFLOW_DEMO_MODE`、`SHIFTFLOW_DEMO_PASSWORD`、`SHIFTFLOW_DEMO_RESET_MINUTES`）、示範帳號、示範工作資料（與前端 `demoWorkspace()` 相同，測試以 Node 實際比對）與 `reset()`。重置先求解示範班表，再於單一 SQLite 交易清除 users、sessions、attempts、workspace、schedules 並重建；閘門為示範模式開啟且密碼合格。
- `backend/app/proxy.py`：`TRUSTED_PROXIES` 解析（未設定不信任、無效值或 `*` 拋錯）與 `client_ip()`：直接連線者受信任時從 X-Forwarded-For 由右往左取第一個不受信任位址。
- `backend/app/auth_http.py`：`GET /api/demo`（關閉 404、`no-store`）；登入限流改用訪客 IP；三個寫入 API 每 IP 每分鐘 60 次（單一程序記憶體計數，429＋Retry-After）；啟動時驗證 TRUSTED_PROXIES；對外網址為 https 時 Cookie 加 Secure。
- `backend/app/local_config.py`：`SHIFTFLOW_PUBLIC_URL` 加入允許的 Origin（Tunnel 後應用程式看到內部 http，原本的 scheme／host 比對會拒絕所有寫入）。
- `backend/app/account_cli.py`：`--demo-reset`。
- `backend/scripts/serve.py`：`APP_HOST`（容器設 0.0.0.0），關閉 uvicorn 內建 proxy 標頭處理，改由上述邏輯判斷。
- `frontend/demo.js`、`login.html`、`app.js`、`app.css`：查詢 `/api/demo`（失敗或 404 視為非示範站）；每頁頂端示範提示；登入頁示範帳號卡與「帶入」，並隱藏「請聯絡管理者」說明。
- `Dockerfile`（移到 Repo 根目錄）：原 `backend/Dockerfile` 不含 `frontend/`，映像無法提供畫面；新版包含頁面與 Vue 檔、`/data` volume、HEALTHCHECK、`USER 10001:10001`。`framework.yml` 的 docker build 改用根目錄。
- `.github/workflows/release.yml`：比照 FlowERP，映像 `ghcr.io/<owner>/agentcraft-shiftflow`，部署指令 `shiftflow <SHA>`。
- `backend/contracts/openapi.json`：新增 `/api/demo`，三個寫入 API 補 429。
- README「公開示範模式」、CHANGELOG、progress。

## 驗證（2026-12-13 實際執行）

- `backend: python -m pytest -q`：79 通過；2 項（`test_postgresql_migration_and_transaction`、`test_database_unavailable_is_503_without_private_details`）需要 `DATABASE_URL`，本機未設定而失敗，與本次修改無關，CI 的 framework 工作流程會以 PostgreSQL 執行。
- 新增 `tests/test_demo.py` 12 項：/api/demo 開關、密碼不合格為 null；重置閘門、清除訪客資料、重跑一致、示範帳號可登入、示範班表 feasible；前後端示範資料一致；TRUSTED_PROXIES 解析與無效值啟動失敗；受信任 proxy 下訪客分別計數、偽造左側無效、未受信任忽略標頭；寫入限流 429；對外網址 Origin 放行、其他 Origin 403。
- `frontend: npm test`：20 通過（新增 demo.test.mjs 2 項；login 測試改為移除所有 import）。
- `docker build .` 後以容器實測：`--demo-reset`、健康檢查 healthy、`/api/demo`、`/login`、`/vue.js`、`/demo.js` 200、示範帳號登入、工作區 12 人、再次重置後舊 Session 401、映像使用者 10001:10001。
- Playwright 截圖（1280、390px，淺色）：登入頁示範卡、示範提示、無水平溢出；登入後週班表 42 人次、覆蓋率 100%。

## 未完成與交接

- 主機端（compose、部署腳本 shiftflow、Ansible 產品清單、每小時重置）由 INFRA-S013 處理。
- 部署前本人需在 Repo 設定 5 個 `DEV_*` Secrets（同 FlowERP），並在 Cloudflare 新增 shiftflow 路由。
- 深色模式截圖、axe 與人工驗收未執行。
- 與未提交的 SHIFT-S011／S012 都修改 `app.css`（及 S012 的 `app.js`），合併時注意衝突；本任務只在 `app.css` 尾端新增、`app.js` 新增兩行 import。
