# SHIFT-S008：README 改為新手友善版使用說明

日期：2026-12-11。任務編號由本人派工指定；分支 docs/SHIFT-S008-readme（起點 origin/develop）。開工時工作目錄乾淨。

## 變更

- README 依共用「使用說明（新手友善版）」寫法改寫：開頭功能條列、重要原則、為什麼做這個、畫面、第一次啟動（每步附成功訊息）、常見情境（含會被擋下的情況）、限制、技術組成與設計重點、驗證與測試、開發紀錄連結。
- 術語第一次出現就地白話解釋；不寫帳密，示範帳號只寫帳號格式，密碼由 `SHIFTFLOW_DEMO_PASSWORD` 提供。
- SHIFT-S007 版 README 保留於 docs/development-log.md 末段（標題下移兩層，內文逐字未改）。
- 未修改程式、設定、測試或套件。

## 以目前程式查證的項目

- 啟動：`backend/scripts/serve.py` 只綁定 127.0.0.1；`backend/app/local_config.py` 與 `backend/.env.example` 的 APP_PORT 預設皆為 8110，程序環境優先。
- 成功訊息：`account_cli` 輸出「帳號已建立。」與 `--seed-demo` 的「已建立 …（…）。」「略過 …」；Uvicorn 輸出 `Uvicorn running on http://127.0.0.1:<埠號> (Press CTRL+C to quit)`（實際啟動確認）。
- 路由與權限：`/login`、`/`（未登入 303 導向 /login）、`/docs`（SHIFTFLOW_ENV=production 時不註冊）；`/api/schedules*` 與 `/api/workspace` 寫入需 manager；同來源與 CSRF 檢查；128 KiB 上限（`backend/app/auth_http.py`、`backend/app/main.py`）。
- 登入限制：帳號＋IP 60 秒 5 次、IP 每分鐘 20 次、工作階段 8 小時（`backend/app/auth.py`）。
- 求解結果三態與前端提示文字、0.8 秒自動儲存、離頁提醒、示範資料取代確認（`frontend/app.js`、`frontend/index.html`）。

## 驗證（2026-12-11 實際執行）

依賴安裝：於暫存目錄建立 Python 3.12.8 venv 並安裝 `backend/requirements.lock.txt`；`npm --prefix frontend ci`（node_modules 受 Git 忽略）。

- 暫時埠 8191 實際啟動（`APP_PORT=8191`，`SHIFTFLOW_AUTH_DB` 指向暫存檔）：出現 Uvicorn 成功訊息；`/login` 200、`/` 303 → /login、`/docs` 200、`/health` 200；測完以 timeout 結束程序並刪除暫存資料庫。未動 8110。
- `account_cli --password-stdin`（暫存資料庫、隨機密碼）：輸出「帳號已建立。」，結束碼 0。
- `npm --prefix frontend test`：17 通過、0 失敗。
- `(cd backend && python -m pytest -q)`：67 通過、2 失敗；失敗皆為 `tests/test_initialization.py` 的 PostgreSQL 測試，原因 `KeyError: 'DATABASE_URL'`（未提供 PostgreSQL），與 README 修改無關。
- `python spikes/test_solver.py`：OK。
- `node scripts/check-standard.mjs`、`node workspace-packages/engineering-standard/scripts/check.mjs`：通過。
- `git diff --check`：通過。
- README 未被雜湊鎖定（engineering-standard.lock.json 只鎖 docs/engineering.md 與 PR 範本）；無測試讀取 README。
- 未執行：瀏覽器驗收腳本、PostgreSQL 測試、Docker 建置、遠端 CI。

## 交接

未 commit、未推送。建議 commit 訊息：`docs(SHIFT-S008): README 改為新手友善版使用說明`。
Portal 全域進度在本次可寫範圍外，未更新，交由派工者同步。
