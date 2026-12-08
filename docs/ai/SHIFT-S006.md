# SHIFT-S006：本機環境埠號設定

日期：2026-12-08。分支：feat/SHIFT-S006-local-port；起點：SHIFT-S005 第六輪 2926621。開工時工作目錄乾淨，任務編號依本次人工派工登記；未更動其他任務。

## 目的與修改

依本人已核准 STD-S008 統一主要入口 APP_PORT。ShiftFlow 前後端同來源，不需 API_PORT，不新增相依或建立新 venv。

- `backend/app/local_config.py`：唯一執行期預設值 8110，讀取 backend/.env，程序 APP_PORT 優先，缺檔使用預設。支援引號、行尾註解與 export，非法值明確拒絕，不執行 shell 展開。
- `backend/scripts/serve.py`：使用呼叫它的既有 Python 環境，與呼叫目錄無關；固定本次 APP_PORT 並以 uvicorn 綁定 127.0.0.1。環境檔只讀 APP_PORT，DATABASE_URL 沿用既有程序環境設定。
- `backend/app/auth_http.py`、`backend/app/main.py`：同來源檢查集中在 middleware，Origin 只接受設定埠號的 HTTP loopback，並須等於請求來源。無 Origin 的既有非瀏覽器請求行為保留；工作階段 CSRF token、角色授權未放寬。
- `frontend/acceptance/local-config.mjs`、`scheduling.mjs`：明確 SHIFTFLOW_BASE_URL 優先，否則透過 Python 共用設定推算；使用 VIRTUAL_ENV、backend/.venv 或 PATH 的 python3。
- `.env.example`、Dockerfile、requests.http、Postman 隱藏 collection 設定、OpenAPI 說明及 README 同步。Postman baseUrl 留空，執行者使用 `python -m app.local_config` 輸出作為變數，不保存第二份預設埠號。
- 新增 Python 設定／Origin／啟動測試與 Node 驗收設定測試，接入既有前端測試入口。更新 README、backend/README、CHANGELOG 與 docs/progress。

## 實際驗證

命令中的 python 使用既有 Python 3.12 venv；未安裝套件。

| 命令／檢查 | 實際結果 |
| --- | --- |
| 在 backend：`DATABASE_URL=postgresql+psycopg://postgres@127.0.0.1:5440/postgres python -m pytest -q --tb=line` | 68 通過、1 失敗；唯一失敗為既有 PostgreSQL migration／交易測試，Operation not permitted。原有 telemetry／httpx 棄用提醒保留 |
| 新增 Python 案例（包含於上列） | 13 通過：缺檔預設、環境檔、程序優先、7 種非法值、預設／環境檔／程序三組 URL 與 HTTP Origin、啟動參數。相同 Host 的外部來源、錯誤埠、HTTPS 與兩個 loopback 間跨來源均拒絕 |
| `npm --prefix frontend test` | 17 通過（含 3 項新增驗收 URL 案例）；首次未接入 index.js 僅跑 14 項，已修正並重跑 |
| `python spikes/test_solver.py` | 3 通過 |
| `node scripts/check-standard.mjs` | 通過，引用 0.3.0 一致 |
| `node workspace-packages/engineering-standard/scripts/check.mjs` | 通過；不代表所有架構／靜態分析完成 |
| `node --test workspace-packages/engineering-standard/tests/consumer.test.mjs` | 11 通過 |
| `python -m compileall -q backend/app backend/scripts backend/tests` | 通過 |
| `node --check frontend/acceptance/scheduling.mjs` 與 `local-config.mjs` | 通過 |
| `postman collection lint postman/collections/scheduling` | 3 請求、0 錯誤／警告；未呼叫真實服務 |
| `postman init --json`／`postman status` | 前者 SecItemCopyMatching failed -50；後者既有 CLI 不支援，未更新工具或雲端工作區 |
| `npm --prefix frontend run build` | 不存在 build script；package.json 亦無型別檢查 script，未導入新工具 |
| `docker build -t agentcraft-shiftflow:local backend` | Docker socket 權限遭拒；沙箱外請求回覆 approval request failed，建置未驗證 |
| `python backend/scripts/serve.py` | 正確選出預設 8110，監聽時 Operation not permitted；沙箱外請求回覆 approval request failed |
| `APP_PORT=9234 python backend/scripts/serve.py` | 正確選出自訂 9234，監聽同樣遭拒，未完成 HTTP 服務驗收 |
| `node frontend/acceptance/scheduling.mjs` | 缺少 Playwright，未完成瀏覽器旅程／人工驗收；未新增套件 |
| `git check-ignore backend/.env backend/.env.local` | 兩者皆受忽略；只提交 .env.example |
| `git diff --check` | 通過 |

舊埠號確認指令（包含隱藏 Postman 設定，排除 Python 快取）：

```sh
grep -RInE '4173|8000|8035|8015|8024|1423|8014|5178' backend/app backend/scripts backend/tests backend/Dockerfile backend/requests.http backend/.env.example frontend/acceptance frontend/tests .github postman --exclude-dir=__pycache__
```

首次找到 `postman/collections/scheduling/.resources/definition.yaml` 的舊 baseUrl；修正後重跑無輸出、結束碼 1（無符合項目）。執行期新預設僅在 local_config.py，範例環境檔依要求亦列預設值。歷史任務／進度文件的舊驗證埠號保留為歷史證據。

## 限制與交接

派工者須在沙箱外分別以預設／自訂 APP_PORT 啟動並執行既有瀏覽器驗收，使用獨立測試資料庫、帳號及 SHIFTFLOW_ACCEPT_RESET=1；腳本會重設工作區。完整 PostgreSQL 與 Docker 建置仍待外部驗證。Docker 同樣使用 loopback 啟動，不宣稱容器埠映射或公開部署可用。

規範與使用技能：已讀專案架構、分層、模組、Python、品質與跨專案管理快照，以及 postman:api-engineer；契約與本地可重跑測試同步，未發布雲端成果。未推送、合併、開 PR 或發布；無 Co-Authored-By。

Portal 全域同步：已嘗試只更新既有 ShiftFlow 摘要並產生 progress，寫入 state.json 遭可寫範圍限制。提權重試回覆 `approval request failed`；未修改全域索引，留待派工者依本文件同步。

本機提交：已執行本任務 20 個檔案的明確 git add 清單，建立共用 Git 的 index.lock 遭 Operation not permitted；提權重試回覆 `approval request failed`。未暫存、未執行 commit、未產生新 SHA，修改完整保留。建議於允許寫入 Git 的環境檢閱並提交：`feat(SHIFT-S006): 本機埠號改由環境檔設定`。
