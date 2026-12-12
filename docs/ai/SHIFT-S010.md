# SHIFT-S010：登入頁補帳號說明

> 任務交接：供派工者與審查者核對修改及驗證，依下列指令重跑測試，再安排瀏覽器與人工驗收。
> 狀態：實作完成，待 Code Review；日期：2026-12-12。
> 分支：feat/SHIFT-S010-login-help；起點：64a0d54；開工時工作目錄乾淨。
> 範圍：帳號說明、登入失敗欄位與中文訊息、錯誤宣告及焦點、對應單元測試。
> 驗證：前端單元測試 18 通過、兩項規範檢查及 git diff --check 通過；typecheck／build 無既有指令。
> 限制與下一步：瀏覽器、E2E、資料庫整合測試與截圖依模式 B 未跑，交由規劃 AI 驗收；未 commit、push、合併或發布。Portal 全域索引超出本次任務與可寫範圍，待派工者同步。

## 任務與閱讀紀錄

任務編號依本人派工登記。已讀 AGENTS.md、README.md、docs/progress.md、docs/engineering.md、登入頁、對應單元測試、後端登入失敗回應及相關共用架構／前端規範。無 `.codegraph/`；依指定嘗試 `rg -n "登入" frontend/src`，該目錄不存在，實際登入頁為 frontend/login.html。docs/engineering.md 沒有名為「任務交接格式」的段落，開頭區塊依其「文件與交接」要求整理，未更動共用鎖定文件。

## 變更檔案與設計決定

- `frontend/login.html`：表單下方加入指定帳號說明。失敗保留帳號、清空密碼；401 顯示帳密錯誤、429 顯示請求太頻繁並保留後端等待秒數、5xx 與網路失敗顯示伺服器無回應，其餘錯誤採中文通用提示。保留既有 role="alert"，失敗後聚焦密碼欄。
- `frontend/app.css`：說明使用既有 14px 字級與可換行樣式，沿用配色、字型及既有 44px 觸控控制項，不新增品牌色。
- `frontend/tests/login.test.mjs`：執行實際登入腳本，覆蓋帳號保留、非空密碼清除、焦點、三類錯誤、429 非 JSON／缺少內容備援與一般錯誤；確認指定說明位於表單下方。
- `docs/ai/SHIFT-S010.md`、`docs/progress.md`：交接與進度。

後端契約維持不變：401 回傳 error 中文字串，429 回傳 error 與 Retry-After。前端以狀態分類，僅從已知 429 格式擷取數字，不直接顯示任意伺服器文字。手機使用既有滿寬卡片、邊界內距與 border-box，新增文字允許換行；390px 實際溢出與螢幕閱讀器宣告仍待瀏覽器／人工確認。

## 實際執行與結果

- `npm --prefix frontend test`：18 通過、0 失敗；完整輸出暫存，僅讀取末尾摘要。
- `node scripts/check-standard.mjs`：工程規範引用 0.3.0 一致。
- `node workspace-packages/engineering-standard/scripts/check.mjs`：內容與格式檢查通過。
- `git diff --stat`：先確認程式差異範圍，再審查三個前端檔案的差異。
- `git diff --check`：通過。

兩項規範檢查僅證明規範一致，並非完整架構或靜態分析通過。本次無新增相依套件，沒有下載依賴。人工檢視差異未見真實帳密、憑證或私人路徑；未執行專用敏感資料掃描。

## 沒跑的項目與原因

- typecheck、build：frontend/package.json 僅提供 test；純 HTML／JavaScript 由後端直接提供，未新增工具或虛構通過結果。
- 瀏覽器／E2E、截圖、需要資料庫的整合測試：依模式 B 明確不執行。
- 後端測試：未修改後端，本次僅確認登入失敗契約。

## 待本人決定

- 無額外產品變更提案；請安排 390px 無橫向捲軸、實際焦點及螢幕閱讀器驗收。
- Portal workspace-management 全域進度由派工者同步，本輪不跨目錄修改。

## 建議 commit 訊息（未執行）

```text
fix(SHIFT-S010): 補登入帳號說明與中文失敗提示

原因：登入頁需要說明帳號來源與密碼重設方式，並協助使用者辨識登入失敗原因。

修改：新增管理者帳號說明，區分帳密錯誤、請求太頻繁及伺服器無回應；保留帳號、清空密碼並聚焦密碼欄，沿用錯誤宣告與既有樣式。

測試：前端單元測試 18 項與兩項規範檢查、git diff --check 通過；無 typecheck／build 指令，瀏覽器與資料庫整合測試依模式 B 未跑。
```
