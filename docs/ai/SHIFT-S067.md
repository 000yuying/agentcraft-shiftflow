# SHIFT-S067 基礎元件與配色交接

日期：2026-12-15。分支：`feat/SHIFT-S067-ui-foundation`；起點 `b3bd3d5`。沿用派工者建立的工作樹與分支，未切換、commit、push、merge 或發布。任務依據：`docs/design/foundation.md`；該檔為開工時已存在的未追蹤檔案，保留原文。

已建立可供後續頁面採用的 Vue 基礎元件與本機展示頁。既有頁面只受到共用 tokens 校正影響，沒有替換範本、重排版面或修改業務邏輯。**尚未畫面驗收**；單元測試及對比數值不能代替本人驗收。

## 檔案與實作

| 檔案 | 內容 |
|---|---|
| `frontend/tokens.css` | 保留既有名稱，修正深色分隔線、警告及 Logo 色，新增缺少的尺度與語意色 |
| `frontend/ui.js` | `UiButton`（primary／secondary／icon）、`UiInput`（一般／搜尋／錯誤）、`UiTabs`（區段／底線切換）、`UiAvatar`、`UiBadge`、`UiCard`、`UiTable`、`UiDialog`、`UiSidebar`、`UiTopbar`、`UiMobileNav`、`UiState`，以 `registerUi(app)` 註冊 |
| `frontend/ui.css` | 獨立元件樣式，配色全部引用 `--ac-*`；44px 點擊範圍，手機主要按鈕 52px |
| `frontend/ui-kit.html`、`frontend/ui-kit.js` | 一般、hover、focus、disabled、error、loading 展示；離線、空白、載入、逾時、404、500、403、維護中各有狀態頁與提示列 |
| `frontend/dev-ui.mjs` | 僅監聽 `127.0.0.1:8167` 的獨立開發伺服器，白名單提供展示資產，不啟動業務 API |
| `frontend/tests/ui.test.mjs` | 9 項新增測試：元件 Vue SSR 輸出、鍵盤切換、對話框焦點、狀態內容、淺深色對比與展示範本實際編譯 |
| `frontend/tests/index.js` | 登記新測試，沿用 Node 內建測試入口 |
| `frontend/tests/redesign.test.mjs` | 舊 S015 色票檢查排除本次已被新規格覆寫的 border／warning／Logo 三色；新版實值由新測試檢查 |
| `docs/progress.md`、本文件 | 任務狀態、驗證及待確認事項 |

未修改後端、套件與鎖檔、既有 `index.html`／`app.js`／`app.css`，也未載入外部字型或圖片。只讀取設計稿中的側欄文字與手機導覽資訊；沒有搬運設計稿 HTML、行內樣式、範本或特殊標記。

## 展示與後續採用

從 Repo 根目錄執行：

```sh
node frontend/dev-ui.mjs
```

預期印出 `基礎元件展示：http://127.0.0.1:8167/ui-kit.html`。開啟此網址可同時看到淺色與深色兩個獨立展示框；可分別直接開 `/ui-kit.html?theme=light`、`/ui-kit.html?theme=dark`，以完整視窗對照 1440px／390px。每框沿用 `theme.js` 的系統偏好與切換機制，但初始指定該框主題；「切換淺深色」按鈕可實際切換。

固定 hover／focus 欄是 CSS 狀態預覽，真實 hover／focus-visible 也有樣式。按鈕、輸入、切換與導覽仍可操作；展示操作只改本頁提示，不寫入任何工作資料。對話框按「開啟對話框」查看，使用原生 `showModal()`、Escape、焦點限制及關閉後焦點歸還。非互動的頭像／標籤／卡片／表格內容沒有不適用的 disabled／錯誤操作；表格捲動區可鍵盤聚焦。

正式 FastAPI 採明列路由，沒有新增 `/ui-kit.html`、`/ui.js` 等路由；只有明確執行這個開發程序才提供展示。這是「只在開發或示範設定可開」採用的開發入口方案，不以可繞過的前端條件隱藏正式頁面。元件目前只在展示頁註冊；後續頁面工單才整合資產路由與 `registerUi`，本次未將現有畫面改接元件。

## tokens 修改與設計稿值

名稱採既有語意，不新增同義品牌別名。

| token | 本次修改／新增 | 設計稿值：淺色／深色 |
|---|---|---|
| `--ac-border` | 深色由 `#FFFFFF14`（.08）改為 .1 | `#DFE4EF`／`rgba(255,255,255,.1)` |
| `--ac-warning` | 原 `#8A5A00`／`#E8AC4A` 改為規格 warnFg | `#6E4A00`／`#FFD978` |
| `--ac-logo-m1` | 深色改為同一深色條 | `#FFD166`／`#141833` |
| `--ac-logo-m2` | 深色改為同一深色條 | `#7FD3A0`／`#141833` |
| `--ac-logo-m3` | 深色改為同一深色條 | `#C3BCFA`／`#141833` |
| `--ac-info-bg` | 新增 infoBg | `#E6E3FD`／`#29244F` |
| `--ac-info-text` | 新增資訊淡底上的文字；採既有 late 同組配色 | `#3C3591`／`#C9C3FB`（規格未單列 infoFg） |
| warnBg → 既有 `--ac-amber-bg` | 不新增同義變數，元件直接沿用 | `#FFF0C2`／`#3A2F12` |
| `--ac-focus-color` | 新增用途 token，引用既有 `--ac-info` | 淺 `#1F6AB0`（本人核准沿用）；深 `#6CB6FF` |
| `--ac-f11/f13/f15/f17/f22/f26/f30` | 新增字級 | 11／13／15／17／22／26／30px，兩主題共用 |
| `--ac-f18` | 新增頭像字級 | 元件表頭像 18px |
| `--ac-radius-6/9/10/14/16/22/44` | 新增圓角 | 6／9（區段切換）／10／14／16／22／44px |
| `--ac-weight-medium/semibold/bold` | 新增字重 | 500／600／700 |
| `--ac-leading-description/body/heading` | 新增行高 | 1.7／1.6／1.3 |
| `--ac-dialog-shadow` | 新增對話框陰影 | `0 20px 40px rgba(20,24,40,.2)` |
| `--ac-transparent` | 新增透明底用途 | `transparent`，讓元件配色全部經過 token |

下列已有同義 token，沿用並核對，未重新命名：

| 設計鍵 → 既有名稱 | 淺色／深色 |
|---|---|
| bg → `--ac-bg` | `#F3F5FB`／`#131418` |
| card → `--ac-surface` | `#FFFFFF`／`#1C1E24` |
| ink → `--ac-text` | `#1A2033`／`#ECE9E2` |
| muted → `--ac-muted` | `#596278`／`#A39E92` |
| brand／brandText → `--ac-primary`／`--ac-brand-text` | `#2E3A8C`／`#9DA8F0` |
| onBrand → `--ac-on-primary` | `#FFFFFF`／`#141833` |
| okText／okBg → `--ac-success`／`--ac-success-bg` | `#1D6B45`＋`#E6F4EB`／`#7FD3A0`＋`#16301F` |
| badText／badBg／badOn → `--ac-danger`／`--ac-danger-bg`／`--ac-on-danger` | `#A3231F`＋`#FCEBE8`＋`#FFFFFF`／`#FF8A80`＋`#3A1E1C`＋`#2A0B08` |
| today → `--ac-today` | `#EDF0FD`／`#23262E` |
| sel → `--ac-staff-selected` | `#EDF0FD`／`#20232B` |
| av → `--ac-staff-avatar` | `#E6E9FA`／`#2A2D45` |
| track → `--ac-track` | `#E6EAF3`／`#2A2D35` |
| lift → `--ac-lift` | 沿用等價八碼色：淺 1px／2px 雙陰影（.06／.04），深 inset 1px（.04） |

既有 12／14／16／20／24／32px、4／8／12px 圓角均保留。既有 staff-avatar／staff-selected 名稱雖帶員工語意，本次依「已有同義名稱優先」共用；若要改為通用名稱，建議另案一次處理引用，不在這次改名。

## 刻意差異及待本人決定

- 焦點色：依共通原則，淺色用既有 `#1F6AB0`，深色才用稿中的 `#6CB6FF`；兩者在卡片底的焦點對比均至少 3:1。
- 輸入框：設計稿 line 框太淡，沿用既有 `--ac-border-strong`（淺 `#747E94`／深 `#6E7380`）辨識欄位；其他分隔線仍採指定 line。
- 區段切換：36px 視覺膠囊置於 44px 原生按鈕內，兼顧設計與觸控；不是把互動高度縮為 36px。
- hover 採內框強調，保留原文字／底色對比；disabled 採 muted／track，不以整體透明度降低可讀性。這些狀態在規格未列精確色值，因此採既有 token。
- 資訊標籤使用 late 同組深字，避免淺色 info 藍直接放在淡紫底上對比不足。所有受測文字組合均至少 4.5:1。
- 區段與底線切換使用 `role="group"`、`aria-pressed`，支援方向鍵、Home／End 與原生 Tab；這是單一內容區的檢視選擇器，沒有宣告不存在對應 panel 的 ARIA tab 關係。若後續要多個獨立 panel，需在頁面層補齊 tab／tabpanel 的 id 關聯。
- **側欄待決策**：規格寫 8 項，但 SFStaff／SFPublish 稿實際列出週班表、員工、申請審核、假勤、工時報表、多店總覽、設定共 7 項。展示預設暫補「排班規則」為第 8 項；可透過 `items` 傳入名單。請本人確認第 8 項名稱與順序，現有側欄未改動。
- 手機導覽提供 SFStaffMobile 管理者的班表／審核／報表／更多，以及店員的班表／申請／可上班時段／我的（`audience="staff"`）；不新增權限或業務流程。
- 展示採本機獨立開發程序，不改後端路由；是否日後另開正式示範設定下的展示路由，留給後續整合決定。

## 尚未做與驗收限制

元件表中的類型皆已提供基礎表示元件，沒有遺漏整個類型。尚未做：既有頁面全面採用、真實門市切換／發布／導覽串接、逐稿像素對照、瀏覽器鍵盤／觸控／螢幕閱讀器驗收。非互動元件與不適用錯誤的元件未捏造錯誤行為。新元件只在開發展示入口提供，不代表所有頁面已完成整合。

**尚未畫面驗收**。`node frontend/dev-ui.mjs` 實際失敗：`listen EPERM: operation not permitted 127.0.0.1:8167`。依規定送出沙箱外重試，工具回覆 `Rejected("approval request failed")`，未啟動服務。另以既有 Playwright 嘗試 Chromium，實際失敗：`bootstrap_check_in ... Permission denied (1100)`；沙箱外重試同樣回覆 `approval request failed`。沒有截圖或瀏覽器通過證據。

## 測試實際結果

`cd frontend && npm test` 最終輸出（Node 內建測試，沿用既有 Vue SSR 風格）：

```text
ℹ tests 63
ℹ suites 0
ℹ pass 63
ℹ fail 0
ℹ cancelled 0
ℹ skipped 0
ℹ todo 0
ℹ duration_ms 717.026084
```

第一次執行為 62 項、61 通過／1 失敗：舊 S015 測試仍要求深色 `--ac-border #FFFFFF14`。依新版規格調整舊檢查範圍，將新配色驗證交由新增測試後通過；其後補展示範本整體 SSR 測試，共 63 項。新增測試不宣稱真實瀏覽器互動已通過。

後端未修改；為共用 tokens 與既有頁面回歸，在 `backend/` 使用本機既有 Python 3.12 隔離環境執行：

```sh
"$SHIFTFLOW_TEST_PYTHON" -m pytest -q tests/test_staff.py tests/test_workspace.py tests/test_scheduling_http.py tests/test_api_contract.py
```

實際摘要：

```text
.......................................................                  [100%]
55 passed, 2 warnings in 6.97s
```

警告為既有 `opentelemetry._logs` 棄用與 Starlette TestClient 使用 httpx 棄用提醒。系統 `python3 -m pytest --version` 回覆 `No module named pytest`，改用既有隔離環境，未安裝套件。未跑完整後端、PostgreSQL 或 E2E，不宣稱這些通過。

另外實際執行並通過：

```text
node --check frontend/ui.js
node --check frontend/ui-kit.js
node --check frontend/dev-ui.mjs
node scripts/check-standard.mjs
工程規範引用 0.3.0：一致。
node workspace-packages/engineering-standard/scripts/check.mjs
工程規範 0.3.0：內容與格式檢查通過。
git diff --check
```

語法與差異檢查成功時無輸出。規範檢查僅代表引用／格式一致，不代表完整架構與品質關卡通過。

## 全域進度交接

Portal `workspace-management/state.json` 超出本工作樹可寫範圍，本輪未更新，待派工者同步。可用摘要：SHIFT-S067 基礎 tokens／12 類 Vue 元件／開發展示頁已實作，前端 63 通過、相關後端 55 通過／2 既有警告；尚未畫面驗收，側欄第 8 項待確認；未提交或發布。此摘要只作驗證索引，不取代 Portal portfolio 的任務定義與人工審查狀態。

## 初驗修正

2026-12-15，依派工者實測結果，在原有未提交基礎元件上修正，未切換分支、commit／push、合併或發布。上方原始交接的「側欄第 8 項待確認」已由本次指示解除：正確為 7 項。同步更正 `docs/design/foundation.md` 的誤記；其他歷史結果不覆寫。

### 逐項做法

1. **展示頁解析**：`ui-kit.html` 所有自閉合 `ui-*` 均改為成對標籤，包括輸入框、分頁、頭像、表格、側欄、手機導覽及狀態頁。元件 JS 內部是 Vue 字串範本，可合法使用自閉合，無須混同 in-DOM 限制。
   - 原整頁 SSR 測試改為先以 Python 標準庫 `HTMLParser` 解析實際 HTML，再輸出成對標籤的範本交由 Vue 渲染；解析輔助檔 `frontend/tests/parse-ui-html.py` 對非 void 元素忽略自閉合斜線。驗證 12 個輸入框（含 6 個搜尋）、12 組分頁、12 個頭像、6 張卡片／表格／對話框／側欄／頂列、12 個手機導覽、96 個狀態頁／提示列、35 個標籤。
   - 反向退化測試刻意還原自閉合輸入框，確實重現搜尋框渲染數量為 0，避免只檢查文字存在或只編譯原始字串而漏失問題。這是針對本頁的解析回歸輔助，並非完整 HTML5 tree builder，不取代瀏覽器驗證。
   - 另新增 `frontend/acceptance/ui-foundation.mjs`，使用既有 Playwright，攔截本機測試網址並提供原始 HTML／Vue 資產，由 Chromium 真正解析、掛載；涵蓋 1440／390 × 淺深色、各元件數量、7 項導覽、手機收合、鍵盤 End、原生對話框置中／雙按鈕／Escape／焦點歸還與水平溢位。本輪啟動受阻，沒有聲稱腳本通過。
2. **側欄導覽**：移除 `navigation` 的「排班規則」，保留週班表、員工、申請審核、假勤、工時報表、多店總覽、設定。新增輸出契約測試確認 7 項。
3. **側欄外觀**：無框、透明列與左側圖示；選取列使用 card 底＋lift 陰影。門市按鈕加入右側箭頭；底部使用者卡顯示姓名及「編號 · 職別／店別」，可由 props 傳入。展示使用虛構資料，圖示採本機文字符號，沒有複製設計稿 SVG／HTML。
4. **手機底部分頁列**：元件預設固定視窗底部、整排等寬、圖示上／文字下、無框無膠囊，選取文字與圖示以品牌色區分。同頁展示多個變體時，限定在展示樣式中以 sticky 呈現於各示例區，避免多個固定導覽互相覆蓋。
5. **狀態頁與提示列**：新增 80px 彩色圓角圖示底板、32px 圖示、24px 標題；除載入中以外提供主要／次要按鈕，另發出 `secondary` 事件。404／500／403／逾時提供小字錯誤代碼；提示列改橫向單列，離線使用警告黃底與深色動作鈕。390px 隱藏視覺上的冗長提示說明，但以裁切方式保留螢幕閱讀器可讀文字；標題與動作仍可見。未實作實際離線暫存或登入流程，這些屬業務功能。
6. **對話框**：展示間距改為 `.ui-example > :not(dialog)`，元件明確 `margin:auto`，保留原生置中。新增主要／次要按鈕標籤與事件，展示「登出／重新登入」。仍用 `showModal()`、原生 Escape／焦點限制和關閉後焦點歸還；既有方法測試保留，新增雙按鈕輸出測試。
7. **次要項目**：標籤改 22px 膠囊圓角；放大鏡絕對定位於搜尋欄位內並預留輸入內距；主要按鈕 border 為 0；停用的選取分頁、側欄、手機導覽與提示列按鈕改 muted／track，不保留啟用態陰影。390px 展示側欄預設收合，原生按鈕可開關，具 `aria-expanded` 與 `aria-controls`；桌面側欄維持可見。

配色仍全部經 `--ac-*`，延用淺深色 token；未改後端、未加套件、未載外部字型或圖片、未搬運設計稿 HTML／行內樣式。保留現有 Vue 事件、欄位 label／錯誤描述、切換鍵盤行為與停用語意。

### 本輪測試實際輸出

`npm --prefix frontend test`：

```text
ℹ tests 64
ℹ suites 0
ℹ pass 64
ℹ fail 0
ℹ cancelled 0
ℹ skipped 0
ℹ todo 0
ℹ duration_ms 822.979959
```

在 `backend/` 使用先前既有 Python 3.12 隔離環境（以 `SHIFTFLOW_TEST_PYTHON` 指向該執行檔）執行：

```sh
"$SHIFTFLOW_TEST_PYTHON" -m pytest -q tests/test_staff.py tests/test_workspace.py tests/test_scheduling_http.py tests/test_api_contract.py
```

```text
55 passed, 2 warnings in 6.88s
```

兩項警告為既有 `opentelemetry._logs` 與 Starlette TestClient／httpx 棄用提醒。系統 `python3 -m pytest --version` 實際回覆 `No module named pytest`；工作樹與主 Repo 的 `backend/.venv` 不存在，改用先前紀錄中的既有環境，未安裝套件。

```text
node scripts/check-standard.mjs
工程規範引用 0.3.0：一致。
node workspace-packages/engineering-standard/scripts/check.mjs
工程規範 0.3.0：內容與格式檢查通過。
```

`node --check` 對 `frontend/ui.js`、`ui-kit.js`、`dev-ui.mjs`、`acceptance/ui-foundation.mjs` 均成功（無輸出）；`git diff --check` 通過。規範一致性不等於整體架構或品質關卡通過。

瀏覽器重跑方式（指向環境中既有 Playwright，不增加本專案套件）：

```sh
PLAYWRIGHT_MODULE=/path/to/existing/playwright/index.mjs node frontend/acceptance/ui-foundation.mjs
```

實際失敗在 Chromium 啟動：`bootstrap_check_in ... Permission denied (1100)`；依沙箱規定送出沙箱外重試，工具回覆 `Rejected("approval request failed")`。尚未進入頁面斷言，沒有截圖、1440／390 深淺色或瀏覽器鍵盤／觸控／螢幕閱讀器通過證據。此失敗與 Python HTML 解析回歸測試通過分別記錄。

### 未做與全域進度

需求列出的六項修正與次要項目均已實作；未完成的是實際瀏覽器版面與互動驗證、逐稿像素對照及人工驗收，原因為上述 Chromium 權限阻礙。未執行完整後端、PostgreSQL、業務 E2E 或部署。

Portal `workspace-management/state.json` 與產生的全域進度超出工作樹可寫範圍，已準備只更新 ShiftFlow 驗證摘要的同步腳本並請求提權，工具回覆 `Rejected("approval request failed")`，因此本輪仍未同步。Portal 目前未找到 SHIFT-S067 索引，未擅自新增或變更 portfolio 任務定義；待派工者同步現有工單的驗證索引。

可交接摘要：SHIFT-S067 初驗修正已實作（展示 HTML 成對標籤、側欄 7 項／外觀、手機導覽、狀態與提示列、雙按鈕對話框及次要樣式）；前端 64／64、相關後端 55 passed／2 既有警告，兩項規範／語法／差異檢查通過；瀏覽器啟動及提權受阻，1440／390 淺深色與人工驗收仍待補；未提交、發布或同步 Portal。


## 第二輪初驗修正

2026-12-15，保留目前工作樹所有既有未提交改動，未切分支、commit 或 push。

- 側欄七項改為自行繪製的內嵌 SVG path，依序為行事曆、雙人、雙向箭頭、葉子、長條圖、店面、齒輪。統一 20px、24 單位畫布、stroke-width="1.5"、stroke="currentColor"、fill="none"、aria-hidden="true"，沿用按鈕文字色與選取／停用規則；不使用 v-html、外部圖檔或套件。
- 手機管理者「報表」改用 ▤；店員保留第一項班表圖示，其餘依序改為 ⇄、◷、◉。
- 僅展示頁以 position:static 保留手機導覽的正常排版空間，避免 sticky 覆蓋展示內容；元件預設仍為 fixed 貼底。
- 提示列圖示框統一為既有 --ac-f20（20px），字級維持 20px，字重改用既有 medium token，避免小圖示受粗體擠壓。新增樣式僅引用 --ac-* 變數。

驗證：實際執行 `cd frontend && npm test`，66 項通過、0 失敗、0 略過（duration_ms 772.203542）。新增 SSR 回歸測試確認啟用／停用側欄七個按鈕皆包含 SVG、必要線條屬性與 path，導覽內無原本七種文字符號；另核對兩角色手機圖示、展示頁正常排版與元件貼底規則、提示列 20px。`node scripts/check-standard.mjs` 與 `node workspace-packages/engineering-standard/scripts/check.mjs` 通過；`git diff --check` 通過。規範檢查僅代表引用與格式一致。

未改後端、未加套件、外部字型或圖片，未複製設計稿 HTML。本輪未執行瀏覽器畫面驗證或後端測試，不宣稱已完成像素對照或人工驗收。Portal 全域索引仍在工作樹可寫範圍之外，待派工者依本節同步；未更動其任務定義或人工審查狀態。

## 圖示與字型修正

2026-12-15，依本人最新共通規則修改；未切分支、commit 或 push，未新增套件、連外下載或修改後端／API。

- 新增全域 `UiIcon`，從 Lucide 1.92.0 官方 SVG 提取節點與屬性，使用 Vue 動態節點綁定，無 v-html。統一 stroke-width 1.8、round linecap／linejoin、currentColor、aria-hidden；側欄七項採 calendar、users、arrow-right-left、leaf、chart-column、store、settings。
- 門市切換、箭頭、管理者／店員手機導覽、狀態頁／提示列、載入按鈕、搜尋及展示標籤均改用 Lucide。既有工作台、登入警告與 404 頁同時移除自繪 SVG／符號，使用官方 SVG 節點；品牌 Logo 保留。既有產品頁未接入尚無正式資產路由的 ui.js，直接內嵌相同官方節點，以免新增無法載入的模組依賴。
- 設計來源為「設計畫板 AgentCraft 七個產品設計提案」。實際比對發現畫板部分 path 與提供的 Lucide 原檔並非逐字一致，本輪依圖形用途選用官方圖示，未搬運設計稿 HTML。手機管理者採 calendar／check／chart-column／menu，店員採 calendar／arrow-right-left／clock／user-circle。
- 自帶 Inter Variable 5.3.2 Latin WOFF2 與 OFL 全文至 frontend/fonts，tokens.css 宣告 font-display swap、100 900 及 Fontsource Latin unicode-range；中文沿用系統字。ShiftFlow 未使用 JetBrains Mono／Fraunces，未複製未使用字型；第三方名稱、版本、授權及來源見 docs/third-party-licenses.md。Lucide 授權全文見 frontend/icons/LICENSE。
- 開發展示伺服器已明列字型路徑與 font/woff2。**正式 FastAPI 目前沒有 fonts 資產路由**；遵守本輪不改後端限制，因此正式頁面仍可能退回系統字型，需後續資產路由工單接續。不可據此宣稱正式環境 Inter 載入完成。

驗證：實際執行 `cd frontend && npm test`，73 tests／73 pass／0 fail／0 skipped，duration_ms 914.107292。新增資產測試已匯入 tests/index.js，驗證產品與展示不含原符號圖示、非品牌 SVG 線條屬性、所有共用 Lucide 節點可 SSR、WOFF2 檔頭與 CSS 路徑、字重／swap／unicode-range、授權與開發路由。既有搜尋／導覽／操作模型及整頁 HTML 解析測試一併通過。替換加號後兩個舊畫面測試曾因要求文字符號而失敗，更新為檢查補人／請假文字後重跑通過。

`node scripts/check-standard.mjs`、`node workspace-packages/engineering-standard/scripts/check.mjs` 均通過（規範引用 0.3.0／內容格式一致）；`node --check frontend/ui.js`、`node --check frontend/dev-ui.mjs` 與 `git diff --check` 通過。不代表完整架構驗證。未執行後端、瀏覽器版面、字型實際網路載入或部署驗收。

Portal 全域進度仍在本工作樹可寫範圍之外，本輪未同步；派工者可依本節同步既有 SHIFT-S067 驗證索引，勿改變任務定義或人工驗收狀態。交接摘要：Lucide／Inter 離線資產、授權及測試已加入，前端 73／73 通過；正式字型路由、瀏覽器與人工驗收待補；未提交或發布。
