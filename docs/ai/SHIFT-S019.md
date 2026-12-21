# SHIFT-S019：員工報班（可上班時段）前端

## 2026-12-21 接續：依本人定案串接 SHIFT-S072

目前狀態：待 Code Review；原目標週來源受阻已解除，以下較早紀錄保留為歷史，不再代表目前入口。本人指定：員工目標週由後端供應、店長截止設定畫面另補設計、本次只顯示已勾時段數，不計算希望工時。

先完成 S072 並通過後端及契約 31 項測試後，再接續本前端。`availabilityPage` 移除外部 week prop，啟動與重試先 `GET /api/availability/windows/current`，取得 week_start 後才 `GET /api/availability/{week_start}/me`；整週保存仍用原 PUT。後端是目標週權威，保留任意星期起點，不從日期推算星期一。無開放週時不呼叫本人 API、不顯示表格／送出鈕，顯示「目前沒有開放報班的週，請等待店長開放」。查詢失敗顯示錯誤與重試，不能當成無開放週。

沿用截止顯示、截止與送出鎖定、時段數、空清單確認及草稿失敗保留，不增加店長設定 UI 或工時計算。重新查詢可取得新的目標週；舊的開放週／本人回應均以 generation 防止覆蓋。已有草稿或正在保存時不重新選週，以免遺失輸入。載入後截止不自動切到另一週，避免草稿誤送；期限仍由後端在保存時強制驗證。

本次 S019 檔案：`frontend/app.js`、`frontend/tests/availability.test.mjs`、`docs/ai/SHIFT-S019.md`。`docs/progress.md` 為兩任務共用交接，拆 commit 時可最後收錄或分段暫存。後端與 OpenAPI 均列 S072。

驗證：

- `npm --prefix frontend test`：81 passed、0 failed。報班測試由 7 項更新為 8 項，包含真實 Vue setup／SSR、查詢順序、無開放週不查本人、星期三起點七日、目標週查詢失敗與重試取得新週、並行過期回應、非法日期不查本人；保留勾選／空清單／保存失敗／截止／防重送與對比檢查。既有工作台 SSR 測試仍輸出元件解析警告，未改其判定。
- 最後調整測試 stub 僅回傳開放週的三個欄位後，`node --test frontend/tests/availability.test.mjs`：8 passed、0 failed。
- `node scripts/check-standard.mjs`、`node workspace-packages/engineering-standard/scripts/check.mjs`：通過；`node --check frontend/app.js`、`git diff --check`：通過。規範一致性不等於全部架構／靜態分析。
- 指定 Python 環境完整後端回歸：144 passed、2 failed，皆為 `tests/test_initialization.py` 缺少 `DATABASE_URL`；未刪減測試或改門檻，實際 PostgreSQL 驗證未執行。
- `node --input-type=module -e "await import('playwright')"`：ERR_MODULE_NOT_FOUND。沒有網路、未安裝依賴，未執行實際瀏覽器、電腦／手機深淺色畫面、真實前後端登入整合、遠端 CI 或人工驗收。

未 commit／push、合併或部署，未修改指定 S037 venv 套件。Portal 超出可寫範圍，待派工者匯入最後回報的 S072／S019 工單留言並更新全域 state.json；建議兩任務均為待 Code Review，附本輪證據與未驗項目。

## 以下為首次實作紀錄（歷史）


日期：2026-12-21。分支：`feat/SHIFT-S019-availability-frontend`；基準 HEAD：`8f95d77`。狀態：部分實作，目標週入口受阻；未完成產品流程、畫面或人工驗收。開工 Git 狀態乾淨，未切換分支、commit、push、合併或部署。

## 依據與範圍

已讀本工作樹 AGENTS.md、README、docs/progress.md、SHIFT-S018／S015／S037 任務紀錄及共用快照的架構、分層、模組、程式設計、Web 前端與跨專案管理規範。沒有 `.codegraph/`，未建立索引。只修改本工作樹前端與任務／進度文件；未改後端、依賴、部署、既有測試判定或唯讀設計稿，未使用網路。

唯讀設計來源為派工指定目錄的 `ShiftFlowMobile2.dc.html`（報班七日表）、`ShiftFlowMobile.dc.html`（員工手機導覽）、`ShiftFlowRequests.dc.html`（主管申請列表），另核對 `ShiftFlowHiFi.dc.html` 與 `ShiftFlowHiFiDark.dc.html`。本輪是 HTML 原始內容對照，**不是瀏覽器畫面比對通過**；沒有發現獨立的電腦報班表或店長逐週截止設定設計。

## 本輪實作

- `frontend/app.js` 新增 `availabilityPage`，透過明確 `week` prop 接收七日區間起點，不從裝置日期、既有班表或星期一推算下週。元件沿用既有 Vue、共用 api 的登入／CSRF／逾時／中文錯誤處理。
- 本人查詢與保存使用 `GET/PUT /api/availability/{week_start}/me`，只送出 `{slots}`，不讀管理者員工清單、不猜員工編號、不改永久排班條件或求解。
- 七日早／中／晚按鈕、選取數、未送出／已送出與未保存修改、空清單整週無法上班的確認、送出中鎖定、成功提示與截止前更新。讀取失敗不顯示假空白；寫入失敗保留勾選供重送。
- 依 API `open` 與含時區期限鎖定編輯，秒級更新畫面且送出前再次核對本機時間；後端仍為期限與授權的權威。截止文字保留 API 原始時差，沒有套用裝置時區或固定星期三。
- 查詢有過期回應防護；跨週保存回應不覆蓋新週。切換頁籤以 `v-show` 保留草稿；離頁原生提醒與登出確認涵蓋未送出修改。
- 主要導覽與手機員工「可上班時段」入口接至 `#availability`。表格採既有 tokens，早／中／晚文字色與底色、44px 按鈕、可聚焦與 `aria-pressed`；未新增圖示，手機入口沿用現有 Lucide 時鐘。
- 元件放在既有 `app.js`，CSS 放在既有 `app.css`，避免要求本次範圍外的後端新增靜態檔路由。

**目前正式入口沒有傳入 week，會顯示「尚未指定報班週，請等待店長提供目標週」。表格及送出僅能在明確傳入 week 後運作；測試使用測試專用日期驗證，不在產品放入假週或假資料。不得將本次交接說成已能完成下週報班。**

## 設計對照與待人決定

| 項目 | 已確認內容與限制 |
| --- | --- |
| 手機七日表 | 對照 Mobile2 的七列、三段、圖例、統計及滿寬送出；設計按鈕 38px，依派工驗收採至少 44px。實際 390px、電腦與淺深色畫面未驗。 |
| 目標週 | API 無目前開放週／開放週清單，設計未提供選週。已詢問本人，尚未取得回答；停止入口供週部分。選項一：新增員工依店長通知輸入週起始日欄位，需核准設計；選項二：後端另案提供權威目標週，再接回設計原本直接載入流程，建議選項二。兩者都不能假定星期一。 |
| 店長截止設定 | 既有 API 可逐週設定，但指定稿沒有設定畫面，本次不自行新增。選項一：另案補畫面設計並確認後實作，建議；選項二：本次不提供設定 UI，由既有 API 管理，員工頁僅讀取。 |
| 希望工時 | 設計有「希望本週幾小時」，API 早／中／晚沒有時數與可自訂班別對照，本次只顯示真實勾選數，不假定每格八小時。選項一：核准本次只顯示勾選數，建議；選項二：先定義班段時數對照／契約再加入工時計算。此部分停止，待確認。 |
| 審核／通知 | S018 為直接整週覆蓋，沒有報班待審流程或通知結果；未模擬「等待審核」或宣稱已通知店長。 |

## 實際驗證

- `npm --prefix frontend test`：**80 passed，0 failed**（既有 73，加新增 7）。未刪改既有測試判定。
- 新增 `frontend/tests/availability.test.mjs`：實際 Vue setup 與 SSR，涵蓋未指定週不發請求、星期三起點七日、21 格按鈕與日期標籤、勾選／取消、21 筆整週 PUT、空清單取消／確認、讀取權限錯誤／重試、寫入失敗保留草稿／重送、未開放／未設定／截止當下鎖定、送出前重查時間、過期載入不覆蓋新週、非法日期不送請求、送出中防重與鎖定。
- 同測試計算淺深色的正文／次要字與卡片底色、三班段字色與底色、主要按鈕字色與底色，共 12 組至少 4.5:1；靜態核對時段按鈕採 `--ac-touch:44px`。這不代表實際瀏覽器所有狀態、溢出與觸控驗收通過。
- `node scripts/check-standard.mjs`：通過，規範引用 0.3.0 一致。
- `node workspace-packages/engineering-standard/scripts/check.mjs`：通過，內容及格式一致；兩項規範檢查不代表完整架構／靜態分析通過。
- `node --check frontend/app.js`、`git diff --check`：通過。
- 瀏覽器工具檢查 `node --input-type=module -e "await import('playwright')"`：失敗，`ERR_MODULE_NOT_FOUND`。未安裝依賴，未執行 Chromium 或截圖；沒有沙箱啟動失敗的宣稱。
- 未執行真實後端整合、後端回歸、真實鍵盤／觸控、電腦／手機深淺色截圖、遠端 CI 或人工驗收。指定 Python 環境未使用、未修改。

## 交接

先確認目標週供應方式，再接上目前保留的 `week` prop，才可驗證完整產品流程；另確認截止設定 UI 與工時顯示取捨。需在有既有 Playwright／Chromium 的環境，使用真實可登入且明確連結員工的帳號與逐週窗口，驗證 1440／390px 深淺色、鍵盤、44px 實測、無橫向溢出及正常／失敗旅程，交本人驗收。

Portal 全域進度超出本工作樹可寫範圍，未寫入；依派工說明由派工者匯入最後回報 ticket 並更新 state.json，建議狀態「受阻」，摘要「報班元件及 API 流程部分實作；80 前端測試通過，目標週來源待本人決定，尚未畫面／人工驗收」。不得標已完成或待部署。


## 2026-12-21 設計比對修正

依派工者實際瀏覽器比對結果，只修正唯讀 `ShiftFlowMobile2.dc.html` 第一支手機「報班：下週可上班時段」的三項落差。保留本工作樹未提交的 S072／S019 成果，未改後端、OpenAPI、依賴、其他版面或測試門檻，未 commit／push。

- 早班選取與圖例改用既有 `--ac-amber`／`--ac-amber-bg`，與週班表示範早班同組；淺深色皆沿用 tokens.css，未新增寫死色值。原 `--ac-early` 為藍色選項，未更動其全域定義。
- 週與期限合為同一段 `MM/DD – MM/DD · 週X HH:mm 前送出`；依截止字串本身的日期計算星期並保留其時分，不轉裝置時區、不顯示秒或微秒。既有截止／關閉鎖定文案保留。
- 早、中、晚圖例後補「空白＝不可」。

`frontend/tests/availability.test.mjs` 新增跨年週區間、T／空白日期分隔、微秒、+08:00／+00:00、午夜時差日期、截止鎖定與琥珀 token 對應驗證；保留對比至少 4.5 與 44px 門檻，對比檢查改核對實際採用的琥珀色。

驗證：根目錄執行指定 `node --test frontend/tests/`：80 passed、3 failed；失敗皆為既有 local-config 測試以程序工作目錄解析 `./acceptance/local-config.mjs`，在根目錄找不到檔案。未修改該測試；於 frontend 目錄執行 `node --test tests/`：83 passed、0 failed（報班 10 項）。兩項工程規範、`node --check frontend/app.js` 與 `git diff --check` 通過。本輪未重新執行瀏覽器截圖或人工驗收；不宣稱畫面驗收通過。Portal 超出可寫範圍，沿用派工者同步流程，請以本段與專案進度補入全域索引，狀態維持待 Code Review。
