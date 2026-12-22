# ShiftFlow 後端初始化

> 下方 SHIFT-S003 區塊為歷史紀錄。現行登入、SQLite 工作區與班表保存方式以根目錄 README 及程式為準；不再是免登入、只存在 localStorage 的流程。PostgreSQL 用於初始化／就緒檢查，業務資料沿用 SQLite。SHIFT-S030 的發布版本與系統內通知契約見 [任務紀錄](../docs/ai/SHIFT-S030.md)；發布檢查範圍尚待本人確認，正式發布目前回 409，沒有外部通知服務。

本機啟動先複製 `.env.example` 為 `.env`、修改 `APP_PORT`，啟用既有 venv 後執行 `python scripts/serve.py`。無檔案預設 8110，程序環境優先；完整方式見根目錄 README 的 SHIFT-S006 段落。

提供程式存活及 PostgreSQL 就緒檢查，供開發者在開始排班功能前確認環境。需 Python 3.12 與 PostgreSQL；資料庫必須為本專案的開發資料庫。

建立隔離環境並安裝 `pip install -r requirements.lock.txt`，以程序環境提供 `DATABASE_URL`（SQLAlchemy 的 postgresql+psycopg 連線格式，不提交帳密）。在本目錄執行：

```sh
alembic upgrade head
python -m pytest -q
python scripts/serve.py
```

瀏覽 /health 應回應 ok；/ready 只有資料庫與 Migration 就緒才回應 ok，故障則 503，回應不包含連線細節。API 契約見 contracts/openapi.json，可重送請求見 requests.http。測試包含 PostgreSQL 交易回復，僅使用合成資料。

`docker build -t agentcraft-shiftflow:local .` 為容器建置方式；本輪尚未驗證映像，不宣稱完成。Migration 必須在啟動服務前由人工確認後執行，容器不自動修改資料表。

## SHIFT-S003：獨立排班核心流程

這個命令列流程供擁有者在資料庫與介面整合前，實際驗證一組人員及班別需求。沿用已鎖定的 OR-Tools，不連接 HTTP API、不修改 PostgreSQL，也不把求解成功視為完整排班產品。

在 backend 目錄使用已安裝 requirements.lock.txt 的 Python 環境執行：

```sh
python -m app.schedule_cli examples/schedule.json
python -m pytest tests/test_scheduling.py -q
```

預期範例回傳 feasible，三個班別分別取得一人，且同人同日不重複排班。修改 JSON 可指定 workers 的 id、available（可用班別識別清單）、max_shifts（這份需求中最多幾班），以及 shifts 的 id、date（YYYY-MM-DD）、demand（需要幾人）。識別須唯一；最多 100 人、100 班；每人每天最多一班。範例只用合成人員識別，不使用真實姓名。

輸出 status 為 feasible（可行）、infeasible（已證明無解）或 unknown（兩秒內未取得可行結果）。CLI 結束碼為 0／1／2，分別表示可行、無解或未確定、輸入錯誤。無解與未確定不輸出部分班表，請調整需求後重跑；輸入錯誤不回顯私人路徑或完整檔案內容。結果只寫標準輸出，不覆寫輸入或其他產品資料。

目前不處理實際工時、班別起訖、法定休息、技能需求、公平性、人工調班及保存；可行結果仍需人工檢查。既有 ERP-S003 正式整合與驗收前置保留，下一步依原 Roadmap 接上產品介面與保存。


## SHIFT-S003 Vue 排班工作台（2026-12-06）

本輪將既有 OR-Tools 核心接上 Vue 3.5.47 操作頁及同來源 POST /api/schedules/solve；不依賴產品資料庫。先在 frontend 執行 npm ci，再在 backend 的既有 Python 隔離環境執行 `python scripts/serve.py`，開啟 http://127.0.0.1:8110/，無須帳號。每行輸入班別識別、日期、需求人數，以及人員識別、班數上限、可用班別；按「產生班表」查看實際求解結果。可行時按「保存排班需求」，重新整理後按「載入已保存需求」重新求解。修改需求會清除過期結果；無解或非法輸入不能保存班表。

需求存在此來源瀏覽器 localStorage，不是 PostgreSQL 正式班表。前端 Vue 由鎖定本機 npm 套件提供，無外部 CDN。API 拒絕超過 128 KiB 或跨來源輸入，求解限時沿用兩秒；僅綁定 loopback 使用，不提供公開服務或正式多人權限。

實際驗證：14 項求解核心／HTTP／頁面測試通過（既有 telemetry 與 httpx 棄用提醒仍在）；真實 Chromium 桌面 1440×1000／手機 390×844 各一條操作通過，涵蓋求解、保存重載、修改後清除結果、無解及錯誤提示、無水平溢出。Postman 初始化成功；目前 CLI 無 status 子命令，組織契約／消費者關係未核對。契約見 backend/contracts/openapi.json，可重跑請求見 postman/collections/scheduling。首次 8013 啟動受既有服務占用，改用 8015，不停止其他程序。

尚缺：人工調班驗證、PostgreSQL 正式保存、登入權限、工時／休息／公平性／法規與效能量測；人工驗收、合併及部署未執行。下一步在既有任務補上人工調整及限制重新驗證，再接資料庫保存。
