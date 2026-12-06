# shiftflow

本專案用途與 Agent 協作開發紀錄見 docs/ai/SHIFT-S002.md。既有私人 Repository、任務編號與 spikes 試作保留；產品尚未完成。

目前採用方向：FastAPI 0.165.1、SQLAlchemy 2.1.10、OR-Tools 9.15.6755、Alembic 1.20.1、psycopg 3.3.9、Python 3.12.8、PostgreSQL 18.3。實際初始化位於 backend/；[決策及驗證](docs/adr/framework-initialization.md)列出成功項目與限制。舊候選說明屬歷史，已由本次人工指定取代。

操作方式見 backend/README.md；開發前先閱讀 AGENTS.md，涉及官方框架 API 時主動讀取附帶的 Agent Skills 與版本文件。

SHIFT-S003 已新增可執行的 [本機排班 CLI](backend/README.md)：輸入合成需求後使用真實 OR-Tools 產生班表，不依賴 HTTP 或 DB。正式介面、保存及完整排班規則仍待接續，不列為完整 MVP。


## SHIFT-S003 Vue 排班工作台（2026-12-06）

本輪將既有 OR-Tools 核心接上 Vue 3.5.47 操作頁及同來源 POST /api/schedules/solve；不依賴產品資料庫。先在 frontend 執行 npm ci，再在 backend 的既有 Python 隔離環境執行 `uvicorn app.main:app --host 127.0.0.1 --port 8015`，開啟 http://127.0.0.1:8015/，無須帳號。每行輸入班別識別、日期、需求人數，以及人員識別、班數上限、可用班別；按「產生班表」查看實際求解結果。可行時按「保存排班需求」，重新整理後按「載入已保存需求」重新求解。修改需求會清除過期結果；無解或非法輸入不能保存班表。

需求存在此來源瀏覽器 localStorage，不是 PostgreSQL 正式班表。前端 Vue 由鎖定本機 npm 套件提供，無外部 CDN。API 拒絕超過 128 KiB 或跨來源輸入，求解限時沿用兩秒；僅綁定 loopback 使用，不提供公開服務或正式多人權限。

實際驗證：14 項求解核心／HTTP／頁面測試通過（既有 telemetry 與 httpx 棄用提醒仍在）；真實 Chromium 桌面 1440×1000／手機 390×844 各一條操作通過，涵蓋求解、保存重載、修改後清除結果、無解及錯誤提示、無水平溢出。Postman 初始化成功；目前 CLI 無 status 子命令，組織契約／消費者關係未核對。契約見 backend/contracts/openapi.json，可重跑請求見 postman/collections/scheduling。首次 8013 啟動受既有服務占用，改用 8015，不停止其他程序。

尚缺：人工調班驗證、PostgreSQL 正式保存、登入權限、工時／休息／公平性／法規與效能量測；人工驗收、合併及部署未執行。下一步在既有任務補上人工調整及限制重新驗證，再接資料庫保存。
