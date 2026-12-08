# SHIFT-S005：週班表與排班管理介面

目的：將文字輸入工作台改為可示範的週班表產品介面。只修改既有 worktree，不建立分支、不提交、不推送、不下載、不發布。人工驗收尚待執行。

## 範圍與修改檔案

- frontend/index.html、app.js：儀表板、週班表、員工與班別增修刪、需求矩陣、角色導覽、保存還原與錯誤狀態。
- frontend/tokens.css、app.css、theme.js、login.html：設計權杖、響應式、深淺色偏好與登入頁。
- frontend/schedule-model.js：純函式示範、驗證、API 轉換、行事曆、摘要與缺額診斷。
- frontend/tests/schedule-model.test.mjs、tests/index.js、package.json：Node 內建測試；目錄入口相容本機 Node 25。
- frontend/acceptance/scheduling.mjs：桌機 1440、手機 390 操作，網址及帳密取程序環境。
- backend/app/main.py、backend/tests/test_scheduling_http.py：四個明確靜態路由與新增 HTTP 測試；未修改既有斷言、求解核心或授權邏輯。
- docs/design/brand.md、README.md、CHANGELOG.md、docs/progress.md、本文件：操作、對比度及交接。

## 資料結構與責任

工作資料包含 start、workers（name、max、types、days）、types（name、time、color）、demand（日期_班名對應人數）。days 為週一 0 至週日 6。worker id 為唯一姓名，shift id 為 YYYY-MM-DD_班別名稱；包含需求為零的班次，available 依實際星期與班別展開，max_shifts 取輸入上限與班次總數較小值。班別名稱最多 69 字，確保完整識別不超過 80 字。

結果只在 feasible 時轉成員工 × 日期格；42 人次／42 人需求時覆蓋率 100%。無解／逾時不畫部分結果，單班可用人數不足列為「可能原因」，仍需使用者檢查跨班衝突及總容量。尚未求解摘要使用破折號。

保存沿用 POST /api/schedules/save，成功後完整工作資料存 shiftflow-workspace-v2。重新整理或手動載入重新求解；任何工作資料變更同步清除舊結果。所有已登入 POST 使用 CSRF，401 導向登入。檢視者從 latest 的 payload/result 重建班表；原契約沒有班別時段或自訂色彩，檢視者以班別名稱順序重建色彩，時段顯示未提供。歷史非自我描述識別不保證可重建所有行事曆欄位。

## 實際驗證

Python 使用派工者指定的既有隔離環境，未安裝套件。

- 以 Node 將 demoWorkspace 經 toPayload 寫入暫存 JSON，backend 內 Python 呼叫 app.scheduling.solve_schedule：feasible，42 人次。
- `cd frontend && npm test`：最終 4 通過。初次 Node 25 無法直接執行 tests/ 目錄，新增 index.js 入口後以同一命令通過，未改變指定 script。
- `cd backend && python -m pytest -q`：首次未設定 DATABASE_URL，31 通過、2 個 test_initialization 失敗。
- `cd backend && DATABASE_URL=postgresql+psycopg://postgres@127.0.0.1:5440/postgres python -m pytest -q --tb=line`：32 通過、1 失敗。唯一失敗為既有 PostgreSQL migration/transaction，TCP 連線回報 Operation not permitted；telemetry/httpx 棄用提醒保留。
- `node --check`：app.js、schedule-model.js、theme.js、tests/index.js、tests/schedule-model.test.mjs、acceptance/scheduling.mjs 全部通過。登入頁內嵌模組另抽取語法檢查。
- 使用既有 @vue/compiler-dom 編譯完整 #app 樣板：通過。初次擷取漏掉開頭根標籤而發生 Invalid end tag，修正擷取範圍後通過。
- `node scripts/check-standard.mjs`、`node workspace-packages/engineering-standard/scripts/check.mjs`：通過，只代表規範一致。
- `git diff --check`：通過。
- WCAG 亮度公式以本機 Python 實算；所有列出的正文與班別組合達 4.5:1，數值見品牌文件。

## 限制與交接

Playwright 腳本已改寫，未執行真實瀏覽器桌機／手機、水平溢出、pageerror 或 axe 驗收，不以樣板編譯宣稱瀏覽器通過。沒有拖曳調班、人工調班驗證、正式 PostgreSQL 保存、工時／休息／勞動法規、公平性或多租戶隔離。需在允許資料庫連線環境重跑完整 pytest，再由派工者以環境提供測試帳密執行驗收腳本。

Portal workspace-management 全域進度未修改：本次授權僅限此 worktree，請派工者同步本紀錄索引。未產生 Commit、PR、部署與人工核准結果。

## 第二輪修正（2026-12-07）

延續同一 worktree 的未提交改版，保留原有測試及後端修改；本輪未修改 scheduling.py、auth_http.py 或 API 契約，未下載套件、建立帳密、提交、推送、合併或發布。

### 修改內容

- 七個前端主要檔案恢復正常分行與 2 空格縮排，具名函式前加入繁體中文用途註解。使用本機另一專案既有 Prettier 排版，沒有安裝或下載工具。
- 移除側欄與頂列標語；空狀態改為「尚未產生本週班表」。頂列依序放搜尋、外觀圖示、產生與保存；搜尋同步篩選週班表及員工名冊。
- 資料載入移至儀表板「資料來源」、週班表空狀態及需求頁的示範按鈕；保存成功文案維持不變。成功與錯誤改成緊湊提示條，錯誤不自動消失。
- 週班表使用緊湊列與小標籤；休班僅保留螢幕閱讀器文字；增加本週已排／上限與「已滿」，底列保留已排／需求及「未滿」提示。手機姓名欄固定，日期欄縮小，表格卡片內捲動。
- 儀表板改為四張摘要、每日各班人力、依班數排序的員工工作量長條及未排滿說明，提供完整週班表連結，不再重複整張班表。
- 登入卡片置中、主色全寬登入按鈕、緊貼輸入框的標籤及卡片外右上角外觀圖示，保留原登入流程。
- 平板保留 144px 側欄；手機抽屜提供遮罩、Esc、導覽後關閉、焦點移入／還原與 Tab 焦點循環。需求輸入於平板／手機縮至 60px。
- 新增每日人力與工作量純函式測試；驗收腳本改從儀表板載入示範，擴充平板、搜尋、儀表板差異與手機抽屜焦點檢查。

### 實際驗證與限制

- `cd frontend && npm test`：5 項通過（保留原 4 項，新增 1 項包含多個統計斷言）。
- `node --check`：前端所有 JS、模型測試、驗收腳本與抽出的登入頁內嵌模組均通過。
- Vue compiler-dom 編譯 #app 樣板：通過；輸出既有非瀏覽器 decodeEntities 提醒。
- 使用指定隔離環境與 DATABASE_URL 執行 `python -m pytest -q`：32 通過、1 失敗；唯一失敗為既有 `test_postgresql_migration_and_transaction`，連線至本機 5440 回報 Operation not permitted。telemetry/httpx 的 2 個棄用提醒保留。
- `node scripts/check-standard.mjs`、`node workspace-packages/engineering-standard/scripts/check.mjs`：通過，僅代表規範一致。
- `git diff --check`：通過。程式檢查 app.css 無直接色碼，亦無媒體查詢以外的 px；新增尺寸與遮罩均集中於 tokens.css。
- 沿用既有文字／背景色彩組合；遮罩只覆蓋背景，沒有新增文字對比組合。
- 派工者回報上一輪真實 Chromium 桌機／手機驗收通過；該證據屬上一輪。本輪未執行真實 Chromium、axe 或截圖比對，不將更新腳本或樣板編譯視為瀏覽器通過。需派工者以環境帳密重跑更新後的驗收腳本。
- Portal workspace-management 位於本次可寫範圍之外，未更新；請派工者同步本段交接索引。原有正式保存、工時／法規與人工調班等限制仍適用。


## 第三輪修正（2026-12-07）

延續同一 worktree，保留既有未提交內容；僅修改前端版面、驗收斷言及交接文件。未修改求解規則、API 契約或 auth_http.py，未下載、寫入密碼、提交或推送。

### 修改內容

- `.table-scroll` 加入相對定位，將空白格的絕對定位輔助文字限制在捲動容器；`.sr-only` 補上 token 化的 -1px margin 與零邊框，保留 overflow hidden、clip-path 與不換行。
- 驗收腳本在產生後週班表顯示 12 列時、切到儀表板並顯示工作量時，分別斷言整頁 scrollWidth 不超過 innerWidth；1440、768、390 三種寬度均會執行。
- 本週狀態標籤與欄位文字不換行；手機本週欄調整為 104px，姓名欄為 88px、表格最小寬為 528px，維持表格容器內捲動並容納「已排／需求」。
- sticky 底列第一格使用深淺色共用的 surface 背景 token，文字不換行，避免與下一格重疊。
- 帳號維持單行、超出省略，加入 title 顯示完整帳號。
- 平板頂列與動作維持同列，減少兩側留白；搜尋框以既有 160px token 為基準可縮小，按鈕不換行。

### 實際驗證與限制

- `cd frontend && npm test`：5 項通過，0 失敗。
- `node --check`：前端 6 個 JS／MJS 檔案（含測試、驗收腳本）及抽出的登入頁內嵌模組全部通過。
- `node scripts/check-standard.mjs`、`node workspace-packages/engineering-standard/scripts/check.mjs`：通過，僅代表規範一致。
- `git diff --check`：通過。
- 本輪未執行真實 Chromium、截圖或 axe；派工者提供的溢出數值為修正前證據，更新後仍需重跑瀏覽器驗收，不以 Node 測試取代版面驗收。
- Portal workspace-management 超出可寫範圍，留待派工者同步本段索引；未合併或發布。

## 派工者技術驗收（2026-12-07）

- 預覽：獨立 worktree 的 backend 目錄啟動 `python -m uvicorn app.main:app --host 127.0.0.1 --port 8017`，帳號資料存本 worktree 受 Git 忽略的 `backend/local-data/`；以 `--seed-demo` 建立 manager／viewer 測試帳號，密碼由程序環境提供，未寫入 Repo。
- `frontend/acceptance/scheduling.mjs`（真實 Chromium，桌機 1440／平板／手機 390，對 8017）：通過。涵蓋登入、載入示範資料、產生班表、12 列週班表、保存、重新整理還原、改為不可行後顯示缺額診斷且保存停用、週班表與儀表板無整頁水平捲動、無 pageerror。
- 第二輪後實測發現：週班表頁在 390／768px 整頁寬度變為 455／992px（空白格 `.sr-only` 絕對定位跑出捲動容器）；第三輪修正後五個頁面在 390／768px 皆為 0 溢出。
- 檢視者登入：週班表 12 列可見，無「產生班表」「載入示範資料」按鈕；第一個 Tab 焦點為「跳到主要內容」。
- 截圖（390／768／1280 淺色與深色，含各頁及登入頁）存於 Repo 外本機路徑，不提交。
- axe-core：本機無安裝，未執行；完整鍵盤操作與人工驗收待本人執行。


## 登入鎖定與離線 API 文件追加修正（2026-12-07）

延續 `feat/SHIFT-S005-ui-redesign`，修改起點為 `82e548d`，工作目錄起初乾淨。保留全部已提交內容，未執行 git add／commit／push、安裝、下載或常駐伺服器。

### 行為與契約

- 鎖定鍵改為正規化帳號與 IP 的組合；同組合 60 秒內五次失敗後拒絕重試。同 IP 另保留每分鐘 20 次失敗上限，A 帳號五次失敗不會鎖住 B 帳號。沿用五次門檻，未改成三次。
- 兩種計數均採第一次失敗起算的 60 秒固定視窗；後續失敗與鎖定中重試不延長期限。成功清除該組合計數；IP 計數仍保留。新鍵前綴避免繼承舊跨帳號鎖定，部署切換時舊限流紀錄不再生效。
- 429 回傳「嘗試次數過多，請 N 秒後再試。」與 Retry-After，秒數向上取整；同時命中兩種限制時採較長等待時間。
- 登入頁使用 danger 背景、邊框及圖示；每次送出立即清空並隱藏舊訊息。非 JSON 或缺少有效 error 文字時使用通用提示。表單明訂 POST 與 action；無 JavaScript 時後端仍只接受 JSON，會回 415，不會以 GET 將輸入帶入網址。
- Swagger UI 5.36.0 從預備資產複製 CSS、bundle、favicon、LICENSE、NOTICE，未複製 map 或不需要的 standalone preset。非 production 提供 /docs、/openapi.json 及 /docs/assets；SHIFTFLOW_ENV=production 啟動時不註冊這些路由，回 404，/redoc 一律停用。停用外部 validator，文件頁無 CDN。
- OpenAPI 3.1 規格使用相對 servers `/`，補上登入 415、429 的 Retry-After、JSON schema 與認證宣告，補齊既有排班請求與回應結構。從 FastAPI 實際路由雙向核對；僅明確排除網頁、前端資產、/docs 與規格文件本身，靜態 Mount 及自動 HEAD／OPTIONS 不列入 JSON API 比對。規格文件路由屬文件服務，不是產品 API。
- 從本機共用規範 Git 歷史 `6623b87` 同步完整 0.3.0 快照（目前提供的規範工作目錄已是 0.4.0，未直接套用），同步引用文件／校驗器，lock 宣告 api.openapi 指向 backend/contracts/openapi.json。
- 測試有效密碼改為程序內隨機產生，不保存明文密碼或輸出帳密。

### 實際執行與結果

使用本機既有 ShiftFlow Python 3.12 隔離環境；以下 python 指該環境，未安裝套件。

- 首次從 Repo 根目錄執行 `python -m pytest -q --tb=line`：收集失敗，因 app 不在模組搜尋路徑。改從 backend 執行。
- `cd backend && DATABASE_URL=postgresql+psycopg://postgres@127.0.0.1:5440/postgres python -m pytest -q --tb=line`：最終 37 通過、1 失敗。唯一失敗為既有 test_postgresql_migration_and_transaction，沙箱連線至本機 5440 回報 Operation not permitted。telemetry／httpx 兩項既有棄用提醒保留。
- 通過案例涵蓋同 IP 跨帳號成功登入、帳號正規化、固定期限不延長、45 秒與 1 秒向上取整、精確到期重試、IP 二十次失敗上限、不同 IP 隔離、雙向路由契約、開發環境文件及本地資產可讀、production 文件／資產回 404。
- `cd frontend && npm test`：7 項全數通過。新增案例執行實際內嵌登入腳本，檢查送出即清空舊訊息、停用按鈕、429 秒數、非 JSON／缺少 error 的通用提示與清空密碼欄；另核對表單 POST/action、提示圖示與背景邊框。
- `node --check frontend/tests/login.test.mjs`：通過；登入腳本亦由上述 VM 實際解析執行。
- `node --test workspace-packages/engineering-standard/tests/consumer.test.mjs`：11 項全數通過，涵蓋 API 宣告、規格基本格式及越界防護。
- `node scripts/check-standard.mjs`、`node workspace-packages/engineering-standard/scripts/check.mjs`：0.3.0 一致性及格式檢查通過；不等於產品架構全部驗收。
- `postman status`：本機舊版 CLI 無此子命令，結束碼 1。遵守無網路限制，未執行需連線的 init／組織契約查詢或雲端發布；本輪以 Repo 契約及 TestClient 為重跑證據。
- `git diff --check`：通過。人工檢閱本輪程式差異與密碼使用點；有效測試密碼由程序隨機產生。未使用專用 secret 掃描工具，不宣稱零洩漏保證。

### 未完成與交接

- 在允許本機 PostgreSQL 連線的環境重跑唯一受阻測試；本輪不宣稱完整後端全綠。
- 真實 Chromium、深淺色提示框視覺、Swagger Try it out 與人工驗收尚未重跑；Node 腳本與 TestClient 不替代瀏覽器畫面驗收。
- Portal workspace-management 超出沙箱可寫範圍，未修改；請派工者依本段同步全域進度。未建立 Commit、PR、合併、發布或人工核准紀錄。

### 本輪修改檔案清單

- `.github/pull_request_template.md`
- `README.md`
- `backend/app/auth.py`
- `backend/app/auth_http.py`
- `backend/app/main.py`
- `backend/contracts/openapi.json`
- `backend/static/swagger-ui/LICENSE`
- `backend/static/swagger-ui/NOTICE`
- `backend/static/swagger-ui/favicon-32x32.png`
- `backend/static/swagger-ui/swagger-ui-bundle.js`
- `backend/static/swagger-ui/swagger-ui.css`
- `backend/tests/conftest.py`
- `backend/tests/test_api_contract.py`
- `backend/tests/test_auth.py`
- `docs/ai/SHIFT-S005.md`
- `docs/engineering.md`
- `docs/progress.md`
- `engineering-standard.lock.json`
- `frontend/app.css`
- `frontend/login.html`
- `frontend/tests/index.js`
- `frontend/tests/login.test.mjs`
- `frontend/tokens.css`
- `scripts/check-standard.mjs`
- `workspace-packages/engineering-standard/.github/pull_request_template.md`
- `workspace-packages/engineering-standard/README.md`
- `workspace-packages/engineering-standard/consumer/check-standard.mjs`
- `workspace-packages/engineering-standard/docs/ai/STD-S006.md`
- `workspace-packages/engineering-standard/docs/engineering.md`
- `workspace-packages/engineering-standard/docs/progress.md`
- `workspace-packages/engineering-standard/docs/quality/api-contract.md`
- `workspace-packages/engineering-standard/docs/quality/code-review-checklist.md`
- `workspace-packages/engineering-standard/docs/quality/quality-gates.md`
- `workspace-packages/engineering-standard/package.json`
- `workspace-packages/engineering-standard/scripts/sync-consumer.mjs`
- `workspace-packages/engineering-standard/standard.json`
- `workspace-packages/engineering-standard/tests/consumer.test.mjs`


## 第五輪：班別顏色可見性（2026-12-08）

延續 feat/SHIFT-S005-ui-redesign，起點 7a9acd3，工作目錄原為乾淨；本輪依使用者最新授權提交，不推送、合併或建立 PR。本文開頭及歷史段落的「不提交」僅適用先前輪次。

### 修改內容

- 「顯示顏色」改為藍、綠、紫、琥珀、玫瑰五種實際色票，使用原生同組 radio，支援 Tab、方向鍵、空白鍵；選中外框與鍵盤焦點外框明確區分。
- 保留 early／mid／late 值，新增 amber／rose；純模型集中白名單、顯示 class 及班名對應，未知值驗證拒絕，顯示容錯退回藍色。班別表單同步檢查白名單。
- 班別列表顯示色塊與白話顏色名稱；週班表每個班別標籤使用共同 token 底色、文字與左側色條，上方圖例顯示色塊、班名與時段。新增色碼皆在 tokens.css。
- 沿用前端 localStorage 工作資料保存；後端只接收 shifts／workers，不含 color 欄位，沒有後端顏色驗證可同步，也未更動 API 或後端。檢視者仍從既有契約重建預設色彩與「未提供時段」，不會取得管理者自訂色彩；跨帳號色彩保存不在本輪實作範圍。
- 擴充純邏輯測試與真實 token 對比度檢查；瀏覽器腳本新增圖例、深淺色非透明且不同底色、原生 radio 方向鍵操作，以及改玫瑰色後重新求解的列表／班表對應斷言。

### 實際驗證

- `npm --prefix frontend test`：9 通過，0 失敗；涵蓋新舊色值、自訂班名對應、未知值拒絕及深淺色五色文字／底色全部至少 4.5:1（WCAG AA）。
- `npm --prefix frontend run build`：結束碼 1，package.json 沒有 build script；本專案直接提供靜態頁與本機 Vue，不宣稱建置通過。
- `node --check frontend/app.js`、`node --check frontend/acceptance/scheduling.mjs`：通過；模型與測試亦已由 Node 測試實際解析執行。
- 使用既有 @vue/compiler-dom 編譯完整 #app：通過，輸出既有非瀏覽器 decodeEntities 提醒；不等同瀏覽器驗收。
- `node scripts/check-standard.mjs`、`node workspace-packages/engineering-standard/scripts/check.mjs`：均通過；僅代表 0.3.0 規範一致及格式檢查。
- `node frontend/acceptance/scheduling.mjs`：結束碼 1，缺少 playwright 套件（ERR_MODULE_NOT_FOUND），未啟動瀏覽器、未安裝套件。實際畫面、方向鍵操作、手機版面與 axe 尚未驗證。
- 後端未修改，本輪未重跑後端或資料庫測試；先前資料庫限制仍見歷史紀錄。
- `git diff --check`：通過。檢閱本輪差異未新增憑證、個資、環境檔或私人路徑；未使用專用敏感資料掃描工具。
- Portal workspace-management 位於可寫範圍之外，未修改；請派工者同步本段全域進度索引。人工驗收及發布未執行。

### 提交受阻

已執行 git add 與本地 commit 指令，但建立共用 Git 中繼資料 index.lock 時遭沙箱拒絕（Operation not permitted），未進入提交。依環境規則重試提權，工具回覆 approval request failed，未能送出核准請求。修改完整保留於本 worktree，尚未暫存或產生本輪 Commit；建議提交標題為 `fix(SHIFT-S005): 顯示班別色票並統一週班表顏色與圖例`。未推送、合併或建立 PR。

## 第六輪：操作流程改版（2026-12-08）

起點 `5353761`，分支 `feat/SHIFT-S005-ui-redesign`，起初工作目錄乾淨。使用者已核准本輪全部需求及本地提交；不推送、不合併、不建立 PR，不加 Co-Authored-By。先前輪次的不提交限制不適用本輪。

### 問題、設計與修改

原本空表格看似空白頁，員工、班別與需求只在前端記憶體，需先求解成功才能保存，也無法將自訂顏色提供給檢視者。本輪採既有帳號 SQLite 的共用單一工作區，不建立另一套資料庫或空殼儲存抽象；產品 PostgreSQL 結構未修改。

- `backend/app/workspace.py`：獨立驗證工作資料及轉換求解輸入。允許空白及不可行草稿，限制有效日期、100 位員工、14 種班別、98 筆當週需求、名稱／時段長度、班數與需求 0～100 整數、星期、顏色白名單及引用；拒絕未知欄位、重複名稱與無效引用。
- `GET /api/workspace`：登入者可讀 `{workspace, result}`，尚未建立時兩者為 null。`PUT /api/workspace` 僅 manager，以 `{workspace, generate?: boolean}` 保存；預設只存草稿並清除過期結果，`generate: true` 由伺服器執行真實求解並保存結果，避免接受客戶端偽造班表。無解與逾時結果也能保存，不要求草稿可行。
- 沿用登入、Origin／CSRF、no-store 及串流讀取 128 KiB 上限。`auth.database()` 以 `CREATE TABLE IF NOT EXISTS workspace` 升級舊 SQLite；既有 schedules、帳號與工作階段不刪除，舊排班 API 仍保留。既有 schedules 不自動轉成新工作區，以免推測缺少的顏色與時段。
- 前端修改後約 0.8 秒防抖自動儲存，寫入依序執行，寫入中再次修改會保存最新快照。顯示已儲存／儲存中／失敗重試；失敗保留畫面與未儲存標記，提供手動重試，離開文件或登出時提示。產生前先等待草稿保存；產生成功即在同次伺服器操作保存結果。
- localStorage 僅讀取舊資料供使用者選擇匯入，伺服器已存在工作區時不提示、不覆蓋，也不再寫回舊鍵。外觀偏好仍留在瀏覽器。初次載入失敗提供重試，載入期間顯示提示；無法載入伺服器資料時停用編輯，避免將空畫面覆蓋已存資料。
- 導覽整併成週班表、員工、班別、需求，摘要卡移到週班表。`#dashboard` 轉為 `#schedule`；只有週班表提供產生動作，移除保存班表及載入已保存資料。
- 各頁提供空狀態、建立資料動作與示範入口，週班表依員工→班別→需求引導。完全空白的週班表提供示範按鈕；其他頁載入示範且已有資料時先確認取代。搜尋無結果也提供說明。
- 人力不足直接列出日期、班別、需求／可用／缺額；無解引導至員工或需求頁調整。檢視者無編輯、示範與產生動作，空狀態顯示「管理者尚未建立班表」，從同一工作區取得姓名、色彩、時段、結果及圖例。
- 保留第五輪五色色票、原生 radio、班表圖例、深淺色 token 與鍵盤抽屜。README 更新目前流程；OpenAPI 新增工作區契約，Postman 新增工作區讀寫請求。

### 實際驗證

使用本機既有 Python 3.12 隔離環境，未安裝套件。命令中的 python 指該環境。

- `cd backend && DATABASE_URL=postgresql+psycopg://postgres@127.0.0.1:5440/postgres python -m pytest -q --tb=line`：**55 通過、1 失敗**。新增 18 項工作區案例全部通過，涵蓋未登入 401、viewer 寫入 403、格式錯誤 422、過大 413、CSRF／Origin、保存讀回、viewer 同結果／色彩、草稿清除過期結果、無解結果、空白保存與舊 SQLite 自動升級不破壞 schedules。
- 唯一失敗為既有 `test_postgresql_migration_and_transaction`，連線 127.0.0.1:5440 回報 Operation not permitted。依環境要求嘗試沙箱外重跑，工具回覆 `approval request failed`，未能送出核准。telemetry／httpx 兩項既有棄用提醒保留。
- 契約定稿後從 backend 執行 `python -m pytest tests/test_workspace.py tests/test_api_contract.py -q --tb=line`：**21 通過**。首次在 Repo 根目錄誤用相對 tests 路徑，結束碼 4、沒有執行測試；改從 backend 執行後通過。
- `git diff --check`：通過；人工檢視修改及新增檔案，未新增憑證、環境檔、資料庫或私人路徑；未執行專用秘密掃描工具。
- `npm --prefix frontend test`（Node 內建 `node --test tests/`）：**14 通過、0 失敗**。新增防抖、失敗重試、寫入中修改依序保存、舊資料匯入判斷、空狀態引導；既有十組深淺色五色色票 WCAG AA 對比度測試仍通過。
- Node 輸出 `demoWorkspace()`／`toPayload()` 至 Repo 外暫存，Python `Workspace.payload()` 比對完全一致；真實 OR-Tools 結果 **feasible、42 人次**。
- `node --check frontend/app.js`、`node --check frontend/acceptance/scheduling.mjs`：通過；模型與測試由 Node 實際解析執行。以既有 Vue compiler-dom 編譯完整 #app 樣板通過，保留既有非瀏覽器 decodeEntities 提醒；不代表瀏覽器通過。
- `postman collection lint postman/collections/scheduling`：**3 請求、0 錯誤、0 警告**。未對真實 HTTP 服務執行 Postman collection，不將 lint 視為行為測試。`postman status` 結束碼 1，既有 CLI 不支援此子命令；未更動雲端工作區或發布內容。
- `node scripts/check-standard.mjs`、`node workspace-packages/engineering-standard/scripts/check.mjs`：通過，僅代表 0.3.0 規範一致與格式檢查。`node --test workspace-packages/engineering-standard/tests/consumer.test.mjs`：**11 通過**。
- `node frontend/acceptance/scheduling.mjs`：缺少本 Repo 的 Playwright 套件而結束碼 1。另以本機 Portal 既有 Playwright 嘗試啟動，預設需要的 Chromium 1255 不存在；指定既有 Chromium 1228 再啟動，於 MachPort bootstrap_check_in 回報 Permission denied，瀏覽器啟動失敗；沙箱外重試亦回覆 `approval request failed`。未下載或安裝瀏覽器，未完成瀏覽器旅程、畫面、axe 或人工驗收。

### 驗收重跑與限制

更新 `frontend/acceptance/scheduling.mjs`：空工作區→逐頁空狀態→示範→產生→重新整理保留→員工改名自動儲存並重載→色票方向鍵／改玫瑰色→重新產生→另一個 viewer 瀏覽器看到同班表及色彩→需求改為不足後顯示白話引導。保留三種寬度、深淺色、水平溢出與 pageerror 斷言。重跑方式及環境變數見 README，腳本會重設工作區，必須用獨立測試服務並明確設定 `SHIFTFLOW_ACCEPT_RESET=1`。

仍為共用單一工作區，沒有多租戶、排班版本歷程或多人編輯衝突合併，後完成的寫入為準。未提供人工調班、工時／休息／勞動法規檢查或正式 PostgreSQL 工作區保存。新工作區可持久保存草稿及顏色，不代表正式產品驗收完成。

Portal 全域進度索引位於可寫範圍外；已準備僅更新既有 ShiftFlow 摘要的腳本並嘗試提權執行，工具回覆 `approval request failed`，未修改全域 state.json 或產生總表。請派工者依本段同步全域索引並執行 progress.mjs／portfolio.mjs --check。本輪未推送、合併、建立 PR 或發布。

### 本輪提交結果

已嘗試 `git add` 本輪明確檔案清單，建立共用 Git 中繼資料 `index.lock` 時回報 Operation not permitted。依環境規則提權重試，工具回覆 `approval request failed`，未能送出核准請求；未進入 commit、未產生新 SHA，全部修改保留且未暫存。建議提交標題：`feat(SHIFT-S005): 新增工作區自動儲存並整併排班操作流程`。派工者可在允許寫入共用 Git 的環境檢閱差異後完成本地提交。
