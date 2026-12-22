# SHIFT-S066 前端狀態畫面交接

這份紀錄供派工者、審查者及人工驗收使用，說明離線、空狀態與載入骨架的實作、限制及重跑方式。狀態：已依 2026-12-22 獨立驗收意見修正，待複審與人工驗收。

## 開工核對

2026-12-22，於既有 `feat/SHIFT-S066-state-screens` 工作樹作業，起始 Git 無未提交差異；修正前以 fast-forward 跟上 origin/develop（546432c，含 SHIFT-S030 發布後端）。已讀 AGENTS.md、README.md、docs/engineering.md、docs/progress.md、唯讀工單、鎖定的架構／分層／模組／程式設計／前端語言與品質規範。沒有 `.codegraph/`，未使用 CodeGraph。

設計來源為本人指定的設計提案目錄；檢視 `SFStatesA.dc.html`、`SFStatesB.dc.html`、`SFStatesMobileA.dc.html`、`SFStatesMobileB.dc.html`、`SFStatesMobileC.dc.html`，包含 light／dark 分支。此次只實作 C-06～C-08；404、403、500、維護與登入逾時不擴充。

開工前已向本人回報落差：

- 身分驗證在 Vue 掛載前等待，沒有畫面；工作資料等待已有 Suspense 文字，但沒有骨架。最初回報「首次載入無提示」不夠精確，後續已更正。
- 已有離線文字、連線恢復時補送工作區及失敗重試，缺少手動重連與結果提示。
- 員工搜尋無結果、空名單、班別、需求與未產生班表已能區分；版面及圖示不符狀態稿。
- 設計稿含固定的門市、人名、週日期、最後同步時間、離線同步筆數、衝突結果、打卡、下載、歷史複製、推播及搶班。現有契約無法支持這些宣稱，不照抄虛構資料。
- package.json 只有 test 指令，沒有 typecheck／build；本輪不新增工具或相依。

## 修改與實際行為

- 載入：身分確認與工作資料等待共用同一個外框（側欄、頂列、內容區骨架）。程式沒有載入成功時，15 秒後以 CSS 顯示「重新載入」，不依賴腳本。
- 離線提示：單列黃底（深色為深黃底）與實心按鈕，文字為「目前離線｜顯示 HH:MM 的資料」；只有實際存在未儲存內容時才加第二行，分別點名班表修改、員工資料、報班、班別表單、暫排與請假。
- 重新連線：確認既有登入後補存班表；確認失敗且瀏覽器顯示有網路時，每 5 秒自動重試；重試途中收到 online 事件會再試一次，途中又斷線則不宣稱成功。
- 重新讀取：沒有未儲存修改、草稿、暫排、請假或開啟中表單時，自動重新讀取班表，有變動時提示「班表有更新」。否則保留本頁內容，提供「重新載入最新班表」（會清除暫排時先確認）。
- 重連成功：綠底「已重新連線」，可關閉；按鈕沿用同一個元素並以 aria-disabled 表示處理中，鍵盤焦點不會掉失。
- 員工名單：只有首次載入顯示骨架，儲存後重新讀取時名單保留。
- 空狀態：檢視者只看到「填寫可上班時段」（主要）與停用的搶班按鈕及說明；管理者可在空狀態內直接產生班表，複製上週班表停用並以白話說明。
- 未改後端 API、依賴清單／鎖定檔或 Portal。

## 驗證證據

環境：Node.js v25.8.2；瀏覽器用本機 Google Chrome，Playwright 借用 portal 既有安裝，未下載或新增依賴。

| 指令 | 實際結果 |
| --- | --- |
| `npm --prefix frontend test`（`node --test tests/`） | 93 通過、0 失敗；既有 SSR 測試仍有元件解析警告。 |
| 在副本把第 1、2、3、6 項改回舊寫法後執行同一套測試 | 對應的新測試失敗。 |
| `PLAYWRIGHT_CHANNEL=chrome PLAYWRIGHT_MODULE=<既有 playwright> SHIFT_SCREENSHOTS=docs/images/SHIFT-S066 node frontend/acceptance/states.mjs` | 1440／390 × 淺深色 × 管理者／檢視者 8 組與載入逾時提示通過。 |
| `python -B -m pytest tests/test_demo.py tests/test_scheduling_http.py tests/test_api_contract.py tests/test_not_found.py`（backend） | 28 通過。 |
| `node scripts/check-standard.mjs`、`node workspace-packages/engineering-standard/scripts/check.mjs`、`git diff --check` | 通過。 |

`states.mjs` 以 Playwright 攔截請求提供虛構資料，不需啟動伺服器或資料庫。本專案沒有 typecheck／build 指令。截圖位於 `docs/images/SHIFT-S066/`，帳號區塊已遮蔽。

## 與設計稿比對（SFStates*.dc.html，目視）

一致：單列黃／綠提示與右側實心按鈕、載入時保留外框、檢視者主要按鈕與說明句。仍有差異：

- 設計稿的同步筆數、衝突結果、打卡、下載班表、班表變動明細、國定假日沒有資料來源，未呈現。
- 管理者空狀態設計稿以「複製上週」為主要按鈕；此功能尚未開放，改以「產生班表」為主要按鈕。
- 手機設計稿有底部導覽；現有週班表頁以頂部「選單」導覽，本單沒有新增。

## 限制與未驗證

- 離線期間別人改了資料，管理者重連補存時仍會整份覆蓋（既有整份覆寫行為）。需要含後端版本檢查的工單。
- 重新讀取只涵蓋班表工作區；員工與報班頁不會自動重讀。
- 未以真實後端與資料庫、實體手機、螢幕閱讀器、Safari／Firefox 驗收。

## 待本人決定與後續提案

1. 完整離線流程（下載、同步衝突、打卡）、歷史複製與搶班：建議本單以現有能力驗收，另開含後端的工單。
2. 提案：重連補存前比對伺服器版本，避免覆蓋他人修改。
3. 提案：SHIFT-S030 已提供發布與系統內通知 API，前端尚未串接，可另開工單。
4. 提案：減少動態效果時，`.skip` 跳到主要內容連結會因全域 `transform:none` 一直顯示（本單之前就存在）。

本次未 commit、push、合併或部署，不更新 Portal；全域進度由派工者同步。
