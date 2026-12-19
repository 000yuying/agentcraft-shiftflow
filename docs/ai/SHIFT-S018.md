# SHIFT-S018：員工報班（可上班時段）後端

供派工者確認業務規則及接手實作。日期：2026-12-19；分支：`feat/SHIFT-S018-availability-backend`。狀態：受阻，等待本人確認以下規則；尚未實作 API、資料表或契約，未 commit／push。

## 範圍及既有依據

目標為員工保存與查詢下週每日早／中／晚可上班時段、顯示截止時間並拒絕逾期送出；員工只能修改本人，店長可查全店。只修改後端、測試及既有 OpenAPI 文件；不新增套件、不修改部署或既有測試判定。

已讀根目錄 AGENTS.md、README.md、docs/progress.md、backend/README.md、SHIFT-S036 任務紀錄、共用快照架構／分層／模組／程式設計／Python 及跨專案管理規範。backend 下未發現額外 AGENTS.md 或技能文件；Repo 無 `.codegraph/`。

- `backend/app/staff.py`：固定員工編號及明確的 `account_username` 連結；不可用姓名猜測本人。
- `backend/app/auth_http.py`：Cookie、來源、CSRF 與 manager／viewer 授權；目前 `/api/staff` 全部限 manager，報班不能直接放寬整份員工資料讀取。
- `backend/app/staff_http.py`：HTTP 邊界、中文 `error` 回應、128 KiB 輸入限制。
- `backend/tests/test_staff.py`：SQLite 真實交易、失敗快照、身分及停用測試慣例。
- `backend/contracts/openapi.json` 與 `backend/tests/test_api_contract.py`：手動維護 OpenAPI 3.1，雙向核對路由與模型。
- `docs/ai/SHIFT-S036.md`：既有系統為共用工作區，沒有店長所屬門市的授權關聯；職別不等於帳號權限。

## 工單留言：待本人確認

以下選項均為提案，尚未套用；停止依賴這些規則的實作，不預填正式契約。

```ticket
{"task":"SHIFT-S018","author":"工程","kind":"待人決定","text":"報班截止如何設定？亦需確認週起始日、業務時區及截止瞬間是否拒絕。不得採用執行主機時區或自行寫死截止日。","options":[{"label":"逐週明確設定","why":"指定目標週與含時區截止時間，未設定不開放，避免假定固定週期"},{"label":"固定週期設定","why":"設定時區、週起始日及截止星期與時間，自動計算下週"}],"recommend":1}
{"task":"SHIFT-S018","author":"工程","kind":"待人決定","text":"截止前能否修改已送出的整週報班？空清單是否表示整週無法上班？","options":[{"label":"截止前整週取代","why":"可修改；相同內容重送不重複新增；空清單表示整週無法上班"},{"label":"送出即鎖定","why":"相同內容可重送，異動需另訂流程；空清單表示整週無法上班"}],"recommend":1}
{"task":"SHIFT-S018","author":"工程","kind":"待人決定","text":"全店查詢缺少門市授權資料，請確認本次是否沿用單一工作區；職別店長不能直接視為 manager。","evidence":["file:docs/ai/SHIFT-S036.md","file:backend/app/auth_http.py"],"options":[{"label":"單一工作區","why":"manager 查全部報班；明確連結帳號的員工僅查改本人，未連結不得猜測身分"},{"label":"按門市隔離","why":"需先定義店長與門市授權關聯，不能依員工可上班門市推測"}],"recommend":1}
{"task":"SHIFT-S018","author":"工程","kind":"待人決定","text":"早中晚與既有可自訂班別如何關聯？是否只保存獨立報班資料，不自動覆寫舊 days/types 或求解條件？","options":[{"label":"獨立報班資料","why":"每日保存早中晚選擇；本次不接求解，避免誤把每日期限變成永久條件"},{"label":"與求解整合","why":"需先指定早中晚與自訂班別對照及新舊條件的優先規則"}],"recommend":1}
```

## 驗證與未執行項目

- `(cd backend && python3 -m pytest -q)`：退出碼 1，`No module named pytest`；測試未執行，沒有任何後端測試通過的宣稱。本工作樹無 `backend/.venv`；未安裝套件。PostgreSQL 也尚未取得專用測試資料庫設定。
- `node scripts/check-standard.mjs`：退出碼 0，工程規範引用 0.3.0 一致。
- `node workspace-packages/engineering-standard/scripts/check.mjs`：退出碼 0，內容與格式檢查通過。
- 新功能測試及 API 契約一致性：未執行，待規則確認與實作。恢復後須涵蓋登入／來源／CSRF、本人與他人、管理者查詢、未連結／停用帳號、非法週與班段、重複班段、空清單、重複送出、截止前／當下／截止後、跨週與時區、失敗交易回復及契約一致性；這是原需求驗收清單，沒有刪減測試範圍。
- 前端、瀏覽器、部署：未執行，本次未修改相關內容。

## 交接

本輪異動僅本文件及 `docs/progress.md`；API 清單：無新增。不得標為功能完成、待人工驗收或已發布。Portal 全域索引超出本工作樹可寫範圍，未同步，待派工者將本任務記為受阻並附本文件。恢復條件：本人回答上述規則，並提供可執行後端測試的既有 Python 環境；資料庫測試另需專用 DATABASE_URL。
