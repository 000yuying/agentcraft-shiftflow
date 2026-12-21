# SHIFT-S072：目前開放報班週唯讀查詢

日期：2026-12-21。任務編號由派工者指定；於既有獨立工作樹及 `feat/SHIFT-S019-availability-frontend` 接續，開工 Git 乾淨。狀態：待 Code Review；未 commit、push、合併、部署或人工驗收。先完成本後端與契約驗證，再修改 S019 前端。

## 規則與實作

本人指定員工目標週由後端提供。多週開放時取「截止時間最近且尚未截止」為派工者指定規則；不假定星期一或由本機日期推算週。截止相同以 week_start 升冪穩定排序，僅作同順位選取。以 aware datetime 比較實際時間，不對帶時差 ISO 字串排序；查詢一次取得現在時間，截止當下不算開放。

新增 `GET /api/availability/windows/current`，沿用 window 登入權限及 no-store，manager／viewer 不需員工連結即可讀取；未登入／停用回 401。路由有兩段固定路徑，不會與 `/api/availability/{week_start}`、`/{week_start}/window` 或 `/{week_start}/me` 衝突。

有開放週：`{"week_start":"2026-12-23","deadline":"2026-12-20T18:00:00+08:00","open":true}`。沒有開放週（未設定或全部已截止）：HTTP 200，`{"week_start":null,"deadline":null,"open":false}`。欄位沿用 window，僅此查詢允許 week_start 為 null。保留原始 deadline 時差。唯讀查詢不新增或修改資料，不更動身分或寫入授權。

## 檔案與驗證

- `backend/app/availability.py`：開放週選取。
- `backend/app/availability_http.py`：唯讀 HTTP 路由。
- `backend/contracts/openapi.json`：新操作及 nullable 週回應契約。
- `backend/tests/test_current_availability.py`：SQLite HTTP、時差排序、多週、空窗口、截止當下、同時截止穩定順序、登入／停用、不需員工連結、no-store、唯讀及契約。
- `docs/ai/SHIFT-S072.md`：本紀錄。共用 `docs/progress.md` 最後彙整兩任務。

使用指定 S037 既有 venv，未安裝或修改其套件。於 backend 執行 `python -m pytest -q tests/test_current_availability.py tests/test_availability.py tests/test_api_contract.py`：31 passed，兩項既有棄用警告。首次在 Repo 根目錄執行因 app 不在匯入路徑而未收集；修正工作目錄後曾發現新測試的 UTC 格式及停用帳號測試準備錯誤，已修正測試後取得上述結果，沒有更改既有測試門檻。

完整後端 `python -m pytest -q --tb=line`：144 passed、2 failed，兩項均為 `tests/test_initialization.py` 缺少 `DATABASE_URL`（PostgreSQL Migration／交易及故障測試尚未實際驗證），另兩項既有棄用警告。沒有刪減測試或調整門檻。兩項工程規範檢查、JS 語法及 `git diff --check` 通過；規範一致性不代表完整架構／靜態分析通過。瀏覽器缺 Playwright，實際整合與人工驗收未執行。不使用網路、不新增依賴；Portal 全域進度超出可寫範圍，交派工者匯入最後 ticket 並同步 state.json。
