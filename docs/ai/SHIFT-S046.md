# SHIFT-S046：兩班間隔不足 11 小時警示（後端）

> 狀態：後端實作與自動測試完成，待人工驗收；日期：2026-12-23。分支：feat/SHIFT-S046-rest-interval（基於 develop `546432c`）。
> 依據：工單 SHIFT-S046（只含後端）；設計稿 SFRules、SFRulesMobile、SFPublish 的 SF-16。

## 這是什麼

排班管理者發布前，可用唯讀 API `GET /api/schedules/rest-interval-check` 找出「前一班下班到下一班上班不足 11 小時」的員工。例如週二晚班 23:00 上班、週三 07:00 下班，週三 15:00 又接中班，只隔 8 小時、缺 3 小時。

本功能**只警示**：不擋發布、不改求解器，也不代表班表已符合勞動法規。

## 規則

- 班表日期是開始日；結束時間早於開始時間者算到隔天。
- 少於 660 分鐘才警示；剛好 11 小時不警示。
- 依實際開始時間排序，與「目前最晚下班的班」比較，長班包住短班也抓得到；重疊時間隔記 0、`overlap=true`。
- 同一天的分段班（例如 07–11 與 17–21）間隔不足也會列出。
- 時間可寫 `HH:MM–HH:MM`（`–` 或 `-`，與前端相同）。格式不符、起訖相同或找不到班別時段，列在 `unchecked_shifts`，該員工不會是 `ok`。
- 上一週：取起始日剛好早 7 天那一週的最新發布版。沒有則 `previous_week.status=not_checked`；交界班次缺時間（例如舊「已保存班表」來源的發布版沒有班別時段）為 `partial`。
- 下一週交界一律不檢查，列在 `unchecked_ranges`。
- 已停用員工不列入。

## 回應重點

沿用 SHIFT-S044 的形狀：`week_start`、`status`、`can_publish`（固定 true）、`counts`、`items[]`（`code`、`name`、`level`）。`level` 為 `ok`、`incomplete`（有班無法檢查）、`warn`（有間隔不足；同時有無法檢查的班時仍列於 `unchecked_shifts`）。`violations[]` 含前後兩班、`rest_minutes`、`shortfall_minutes`、`overlap`；另有 `min_rest_minutes`（設計稿「本週最短間隔」）、`previous_week`、`unchecked_ranges`、`limitations`。

錯誤：未登入 401、非管理者 403、沒有工作區或可行班表 404、寫入方法 405。

**權限**：僅排班管理者。原因是回應含上一週發布版的他人班次，而現有規則中發布紀錄只有管理者能讀。這點與 SHIFT-S044（檢視者可讀）不同。

## 檔案

- `backend/app/rest_interval.py`、`backend/app/rest_interval_http.py`、`backend/app/main.py`（追加安裝 2 行）。
- `backend/contracts/openapi.json`：只追加 1 個路徑與 5 個 `RestInterval*` schema。
- `backend/tests/test_rest_interval.py`。無新資料表、無新依賴，示範重置不需調整。

## 驗證（2026-12-23 實際執行）

在 backend，以臨時容器 `shift-s046-pg`（postgres:18.3-alpine，127.0.0.1:55446）設定 `DATABASE_URL`，前端以 `npm ci` 安裝：

```sh
alembic upgrade head
python -m pytest -q -p no:cacheprovider tests      # 196 passed，2 個既有棄用警告
node scripts/check-standard.mjs                    # 一致
node workspace-packages/engineering-standard/scripts/check.mjs  # 通過
```

反向驗證（暫時改壞程式後確認測試失敗，之後還原）：`<` 改 `<=`、門檻減 1 分、拿掉跨日加一天、只比相鄰班、忽略上週、上週取用範圍縮 1 天、無法解析當通過、把上週內部間隔列入本週，均有測試失敗。

測試後已移除容器與 `frontend/node_modules`。未做瀏覽器驗收（本工單無畫面）。

## 限制

- 只看班表登記時間，不含打卡、加班、臨時換班。
- **法規例外未處理**（例如經同意縮短間隔、輪班換班的特別規定），請本人人工確認；本文件不判斷法規內容。
- 上一週只認起始日剛好早 7 天的發布版；未發布的草稿不算。
- 檢查對象是工作區班表，不是舊 `schedules`（已保存需求）或本週發布版。
- 不提供設計稿的「改成晚班」等自動修正建議。
- 發布回應既有的 `limitations` 仍寫「休息未檢查」，本工單未改發布流程。

## 合併衝突

與尚未合併的 SHIFT-S044（PR #30）沒有相依，但兩者都在 `main.py` 結尾、`openapi.json` 的路徑與 schema 結尾、`docs/progress.md` 結尾追加內容，後合併者需手動保留兩邊。

## 待決定

1. 是否擋發布。設計稿 SFPublish 把本項標為「必須修正」（擋下），派工指示為只警示，目前照後者。建議：發布時列出清單並要求管理者確認、記錄原因，不硬擋（例外情形尚未建模）。
2. 檢視者是否可讀本檢查（目前不可）。
3. 同一天分段班的短間隔是否仍要警示（目前會）。
