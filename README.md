# shiftflow

本專案用途與 Agent 協作開發紀錄見 docs/ai/SHIFT-S002.md。既有私人 Repository、任務編號與 spikes 試作保留；產品尚未完成。

目前採用方向：FastAPI 0.165.1、SQLAlchemy 2.1.10、OR-Tools 9.15.6755、Alembic 1.20.1、psycopg 3.3.9、Python 3.12.8、PostgreSQL 18.3。實際初始化位於 backend/；[決策及驗證](docs/adr/framework-initialization.md)列出成功項目與限制。舊候選說明屬歷史，已由本次人工指定取代。

操作方式見 backend/README.md；開發前先閱讀 AGENTS.md，涉及官方框架 API 時主動讀取附帶的 Agent Skills 與版本文件。

SHIFT-S003 已新增可執行的 [本機排班 CLI](backend/README.md)：輸入合成需求後使用真實 OR-Tools 產生班表，不依賴 HTTP 或 DB。正式介面、保存及完整排班規則仍待接續，不列為完整 MVP。
