# SHIFT-S020：後端員工報假

> 狀態：實作與自動測試完成，待 Code Review 與人工驗收；日期：2026-12-22。
> 分支：feat/SHIFT-S020-leave-request-backend；起點：origin/develop（6e60ab1）。
> 依據：工單 SHIFT-S020（Portal tasks）與設計畫板「AgentCraft 七個產品設計提案」的 ShiftFlowMobile2（報假）與 SFAbsenceMobile（臨時請假、可事後補證明）。
> 範圍：只含後端、OpenAPI 與測試；審核（核准／退回）屬 SHIFT-S024，前端屬 SHIFT-S021，皆不在此任務。

## 這是什麼

員工用自己的帳號送出請假申請，可查詢、在待審時撤回，並附上就醫證明等檔案。管理者可查詢全部申請與下載附件，但不能代員工送出、撤回或補附件。

## API（細節見 backend/contracts/openapi.json）

| 路徑 | 說明 |
| --- | --- |
| `POST /api/leave-requests` | 建立；單日，假別 特休／事假／病假／公假／喪假，時段 `full`／`am`／`pm`（整天／上半天／下半天），說明最多 500 字。狀態為 `pending`。 |
| `GET /api/leave-requests` | 員工回本人；管理者回全部；可用 status、code、date_from、date_to 篩選，以 limit（1～500，預設 500）與 offset 翻頁；`total` 是符合條件的完整筆數。 |
| `GET /api/leave-requests/{id}` | 單筆；他人的申請回 404。 |
| `POST /api/leave-requests/{id}/withdraw` | 本人撤回待審申請，保留紀錄；重送回相同結果。 |
| `POST /api/leave-requests/{id}/attachments?filename=` | 本人上傳附件（請求本體為檔案位元組）。 |
| `GET /api/leave-requests/{id}/attachments/{aid}` | 本人或管理者下載，一律 attachment 並加 nosniff。 |

## 設計取捨

- 沿用既有 SQLite 與登入：新增 `leave_requests`、`leave_attachments` 兩張表（`auth.database()` 建立，不是 Alembic；Alembic 只管 PostgreSQL 的初始化資料表，與現有員工、報班一致）。示範重置 `demo.reset()` 已一併清除。
- 身分沿用報班規則：以 `account_username` 明確連結的員工為準，未連結一律 403。
- 附件不用 multipart（避免新增依賴），改以原始位元組上傳；僅收 JPEG、PNG、PDF，以檔頭比對類型，單檔 5 MiB、每筆最多 5 個；存資料庫 BLOB，不寫入檔案系統。
- 同一員工同一天若已有進行中（pending／approved）且時段重疊的申請回 409（整天與任一時段重疊；上半天與下半天可並存）；撤回後可重新申請。
- 狀態值預留 approved、rejected 給 SHIFT-S024；目前只會產生 pending 與 withdrawn。已非 pending 的申請不可撤回、不可補附件（409）。
- 寫入沿用每 IP 每分鐘 60 次限流、同來源與 CSRF。

## 待人決定（附建議）

1. **多日請假**：設計稿一次選一天，「病假三天以上需證明」暗示會有多日。建議先維持單日，多日由前端逐日送出；若要區間，另開工單改為 start／end。
2. **假別餘額與證明強制**：設計稿有「特休剩 5.5 天」與「病假三天以上需上傳證明」，但假別規則屬 SF-22。建議本任務不檢查，待假別／特休工單提供餘額後再加；目前附件一律選填、可事後補。
3. **過去日期與提前量**：目前只擋 2000–2099 以外日期，允許補請過去日期與當天（SFAbsence 是臨時請假）。建議先允許，是否限制補請天數待決定。
4. **核准後撤回**：目前只有 pending 可撤回。建議核准後撤回走「取消核准」並通知店長，由 SHIFT-S024 一併定義。
5. **刪除附件**：目前不提供。建議待人決定是否需要（誤傳個資）；若需要，只允許本人於 pending 時刪除。
6. **半天時數與請假類別名稱**：上／下半天不換算時數與時段；假別用設計稿五項，與 SFLeave 的完整勞基法假別（婚假、產假等）不同。建議等 SF-22 假別規則工單統一。
7. **通知店長**：設計稿「送出後通知店長」依賴通知功能（SHIFT-S030 一類），本任務未做。
8. **列表分頁**：已於 2026-12-23 補上（見下方審查修正）。

## 2026-12-23 審查修正：列表分頁

- 問題：超過 500 筆時直接截斷，`total` 又是截斷後的筆數，管理者會漏看較早的申請且無從得知。
- 作法：加入 `limit`、`offset`；同一交易內另查完整筆數；依日期、編號新到舊排序，同一天多筆時順序仍固定。回應維持 `items`、`total` 兩個欄位，未帶參數時仍回前 500 筆，但 `total` 改為真正總數。員工的總數只算本人。
- 限制：翻頁期間若有新增、撤回或審核，後面各頁會位移，用戶端應從第一頁重新讀取。前端（SHIFT-S021）需自行翻頁。
- 驗證：新增測試在修正前失敗；臨時 PostgreSQL 18.3 執行 `alembic upgrade head` 後，後端全套 `pytest -q` 210 passed，前端 83 passed，兩項規範與差異檢查通過。

## 驗證

見 docs/progress.md 本任務段落與交接回報；本任務未 commit、push、開 PR，未改 Portal。
