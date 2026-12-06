# ShiftFlow 後端初始化

提供程式存活及 PostgreSQL 就緒檢查，供開發者在開始排班功能前確認環境。需 Python 3.12 與 PostgreSQL；資料庫必須為本專案的開發資料庫。

建立隔離環境並安裝 `pip install -r requirements.lock.txt`，以程序環境提供 `DATABASE_URL`（SQLAlchemy 的 postgresql+psycopg 連線格式，不提交帳密）。在本目錄執行：

```sh
alembic upgrade head
python -m pytest -q
uvicorn app.main:app --host 127.0.0.1 --port 8012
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
