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
