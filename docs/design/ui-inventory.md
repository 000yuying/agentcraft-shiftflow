# ShiftFlow UI 現況盤點

工單：SHIFT-S068；日期：2026-12-15；規範來源：本人同日制定的「UI 元件與圖示規範」。只盤點，不修改程式。

## 基準與判讀限制

- 基準為續作工作樹 HEAD `98c2a16b1c0d1b83cfbf8cc5e3699aa280fe7ddd`（合併 SHIFT-S067 的 PR #17），沿用 `feat/SHIFT-S068-ui-guidelines`；已含員工前端與基礎元件。開工保留 AGENTS.md、交接與本盤點半成品，重新核對目前第一方程式；未連網核對遠端。
- 下列位置均為此 SHA 的 Repo 相對路徑與行號；依第一方 HTML、JS、CSS 與測試靜態判讀，未執行瀏覽器。第 10 條的判定是改版待辦，不能取代實際產品品質、觸控、鍵盤、深淺色及無障礙驗收。
- `frontend/package.json:6` 僅有 Vue 3.5.47，沒有元件庫、Tailwind、Lucide 或 Vite；`:9` 僅有 test script，沒有 build。FastAPI 提供 HTML 與各資產。
- 指定目標：Vite + Vue 3、Tailwind CSS、shadcn-vue／Reka UI、Lucide（本人指定 `@lucide/vue`）、自帶 Inter。套件識別、相容版本、維護、授權與大小待後續工單在可連網且經本人核准後確認，本輪未查證或安裝。下列元件名稱為遷移對應建議，不代表已存在依賴。
- 過渡期：不新增自刻基礎元件；圖示採 Lucide 原始 SVG，彈窗採原生 dialog。既有自刻元件列為遷移債務，這次不改。

## 頁面與工作流程

同一 `index.html` 以 hash 切換四個業務頁；員工頁依角色呈現管理或受限自助畫面，不是獨立後端頁面路由。

| 頁面／位置 | 用途與主要工作流程 | 目前呈現 | 第 10 條靜態評估 |
| --- | --- | --- | --- |
| 登入 `/login`；`frontend/login.html:20` | 帳密登入→處理 401／429／連線失敗→進入首頁；示範時帶入角色帳密 | 單欄表單、錯誤提示；`frontend/demo.js:28` 動態示範帳號卡 | 表單符合工作流程；登入容器 12px 圓角與陰影、示範角色卡可簡化成列表。未見漸層。保留密碼清空、錯誤聚焦與等待狀態 |
| 週班表 `/#schedule`；`frontend/index.html:157` | 建班別／員工／需求→求解保存→檢視覆蓋率／缺額→搜尋、列印→暫排補人／頁面內請假 | 依員工／依時段兩張語意表格、色彩圖例、摘要卡、缺額清單、補人抽屜／浮層與行內請假表單 | 表格適合排班；`.card` 全面套 16px 圓角與陰影，班格又套 10px 圓角，層次偏多。時段格、人員 chip 與請假區密度需實測；缺額提示與下方摘要有重複。無漸層 |
| 員工管理 `/#workers`；`frontend/index.html:12` | 搜尋／篩選清單→選員工→職別技能／基本資料／門市薪資三分頁→保存、停用／恢復 | 桌面清單＋詳情分割檢視；手機列表／詳情切換；技能列、文件列、歷史、表單、文件 dialog | 分割檢視符合操作效率；詳情大量 `.staff-card` 與清單都套陰影、16px 圓角，篩選膠囊 22px 圓角。可改欄位群組、分隔線與平面清單；保留必要工作分組，避免全卡片化。無漸層 |
| 員工自助受限版 `/#workers`（viewer）；`frontend/index.html:250` | 查看登入身分與尚未開放說明、登出 | 身分、技能與聯絡設定等多張卡、停用按鈕、手機底部導覽 | 尚未有本人資料授權流程，不可誤認完整自助功能；重複卡片可整併清單，維持未開放狀態。無漸層 |
| 班別 `/#types`；`frontend/index.html:251` | 新增／編輯名稱與時段、五色色票→保存；刪除連動需求與人員引用 | 表格＋行內表單、原生 radio 色票、空狀態 | 表格／表單符合用途；外框仍用 16px 陰影卡，應降低裝飾並統一表單密度；不是每列一張卡。無漸層 |
| 人力需求 `/#demand`；`frontend/index.html:334` | 設週起始日→輸入每天各班人數→自動儲存；改起始日會清空需求 | 日期輸入＋可橫捲需求矩陣（number input） | 矩陣適合批次操作；外框同樣套陰影卡。手機欄寬、鍵盤連續輸入與唯讀狀態需驗收。無漸層 |
| 找不到頁面；`frontend/404.html:12` | 錯誤導引→回班表或上一頁 | 中央說明容器、問號裝飾、兩個操作 | 資訊清楚；可移除不必要裝飾，統一圓角與字級。無漸層 |
| 元件展示 `/ui-kit.html`；`frontend/ui-kit.html:4`、`frontend/ui-kit.js:4` | 開發者比較淺深色→六種互動狀態→操作按鈕、輸入、切換、對話框及角色導覽；展示八種狀態頁／提示列 | 雙 iframe 對照、元件網格、卡片、表格、原生 dialog；獨立 `frontend/dev-ui.mjs:4` 白名單供應，不是正式 FastAPI 路由 | 展示網格便於比較，不代表業務頁應全卡片化；`.ui-card`、側欄選取與帳號卡仍有陰影／圓角。自刻互動與圖示均列入遷移，不能因已合併而豁免；無漸層 |
| 開發用 `/docs`；`backend/app/main.py:131` | 本機查看 API 契約與試送請求；production 關閉 | 本地 Swagger UI 套件頁面 | 成熟套件標準介面，非四頁業務後台；不逐一改寫其內部元件／圖示，升版另案管理 |

共用外殼：`frontend/index.html:55` 側欄、手機選單、帳號、深淺色、儲存／離線狀態；`:397` 員工手機底部導覽。管理者與檢視者權限需保留。尚未開放的申請、假勤、報表、多店、設定只是 disabled 入口，未算成已實作頁面。

## 基礎元件與遷移對應

難度含行為與測試調整，不只替換 HTML；高風險項目不可順便擴充業務契約。原生 input／select／table 本身不是自行重造瀏覽器，但目前外觀與組合皆由專案維護，亦列入統一範圍。

| 現況與位置（檔案:行號） | 指定組合的對應 | 難度／主要風險與必要回歸 |
| --- | --- | --- |
| 全域 button／input／select 外觀 `frontend/app.css:15`，登入 `frontend/login.html:23`，業務表單 `frontend/index.html:26`、`:294`、`:351` | shadcn-vue Button、Input、Label、Textarea、Select、Checkbox、RadioGroup；Form 視驗證需求採用 | 中；v-model、number／null、label、disabled、required、送出與錯誤聚焦不可遺失。Form 若需額外依賴仍須核准 |
| 員工分頁 `frontend/index.html:29`、`frontend/app.js:198` | Tabs（Reka UI 行為） | 中；保留選取狀態、Home／End／方向鍵、跨分頁驗證後定位，不可漏存隱藏欄位 |
| 員工分類、職別／僱用類型、門市選擇、四級技能 `frontend/index.html:17`、`:31`、`:34`、`:45` | ToggleGroup／RadioGroup、Checkbox、Button；技能保留業務規則、Progress 僅作顯示 | 中至高；單選／複選語意、級別循環、主店必屬可上班門市、篩選狀態與人員識別 |
| 文件詳細 `frontend/index.html:51`、`frontend/app.js:205` | 過渡保留原生 dialog；Vite 後 Dialog | 中；開關、Escape、焦點返回、背景阻擋、文件空值。現有 showModal 不可退化成只有 role 的浮層 |
| 原生 confirm `frontend/app.js:97`、`:153`、`:747`、`:758`、`:799` | 過渡原生 dialog；Vite 後 AlertDialog | 高；同步 confirm 改非同步確認，需測取消後不離頁／不停用／不取代示範／不清暫排／不登出；不能漏接未儲存防護 |
| 手機導覽遮罩與自管焦點 `frontend/index.html:57`、`frontend/app.js:355` | Sheet；需要時 NavigationMenu／DropdownMenu | 中；響應式、Escape、焦點圈限／返回、inert 與導覽後收合；門市切換仍 disabled |
| 補人桌面浮層／手機抽屜 `frontend/index.html:398`、`frontend/app.js:260`、`:270`、`:302` | Popover＋Sheet／Dialog | 高；定位、視窗縮放、背景互動與焦點、候選排序、每天一班與每週上限、暫排不持久化；不可當成一般提示框 |
| 表格與橫捲 `frontend/index.html:172`、`:190`、`:267`、`:362` | Table＋ScrollArea；週班表仍為業務矩陣 | 高；保留 th／caption、固定欄、窄螢幕、列印、搜尋、缺額與顏色圖例；不為導入元件而增加未用的資料表依賴 |
| 日期欄 `frontend/index.html:33`、`:39`、`:353` | DatePicker（Calendar＋Popover）／Input | 中至高；日期字串、時區與 null、週起始日改變會清空需求，需特別測試；日期相關額外依賴需核准 |
| 儲存、錯誤、離線、求解、示範提示 `frontend/index.html:103`、`:139`、`:161`，`frontend/demo.js:19` | Alert、Badge、Progress；非阻斷通知可評估 Sonner | 中；role=status／alert、讀屏播報、重試、離線補送及求解等待不可只剩顏色；Sonner 涉及新增套件須另核准 |
| 色票 `frontend/index.html:309`，切換檢視 `:169`，文件 details `:33`，頭像／標籤／卡片 `:19` | RadioGroup、ToggleGroup、Collapsible／Accordion、Avatar、Badge、必要時 Card | 低至中；色票值 early／mid／late 等契約不變；頭像姓名首字仍是身分內容，不當 Icon；保留文件欄位驗證 |

目前有集中於 `frontend/ui.js:74` 的 12 個共用表示元件，`ui.css` 提供樣式，`ui-kit.js:9` 註冊於展示頁；業務 `app.js` 尚未引用這套元件，仍自行組合 HTML 與行為。這些元件不是成熟套件實作，須與業務頁一起遷移，避免形成兩套基礎設施。`StaffPage`（`frontend/app.js:62`）與 Workspace 仍混合範本及業務行為。Vite 後集中標準元件包裝，再分離頁面組合，資料模型與 API 不因樣式遷移改寫。目前沒有頁碼分頁、toast 通知或完整日期選擇浮層；未來有需求使用 Pagination、通知／日期標準元件，不新增自刻版本。

### 已合併的共用元件也須遷移

| 位置與現況 | 指定組合的對應 | 難度／風險 |
| --- | --- | --- |
| `frontend/ui.js:2` UiButton、`:6` UiInput | Button、Input、Label／錯誤說明 | 中；保留 loading 防重送、attrs、v-model、aria-describedby；不直接套用只收 String 的模型到 number／date |
| `frontend/ui.js:12` 自刻鍵盤移動、`:22` UiTabs | ToggleGroup；真實分頁用 Tabs | 中；目前是 aria-pressed 按鈕群組，並非 tab／panel；保留方向鍵、Home／End、跳過 disabled |
| `frontend/ui.js:28` UiAvatar、`:29` UiBadge、`:30` UiCard | Avatar、Badge、按用途採 Card | 低；姓名備援、非色彩狀態、減少無用途卡片與陰影 |
| `frontend/ui.js:31` UiTable | Table／ScrollArea | 中；caption、表頭、今日欄、窄螢幕可捲動；不取代週班表專屬資料模型 |
| `frontend/ui.js:35` UiDialog | 過渡保留原生 dialog；Vite 後 Dialog | 中；showModal、Escape、焦點返回、雙按鈕事件與關閉順序 |
| `frontend/ui.js:51` UiSidebar、`:55` UiTopbar、`:56` UiMobileNav | Sidebar、Sheet、Button／導覽組合 | 中；七項導覽、角色差異、aria-current、手機固定底列與安全區；保留業務尚未開放限制 |
| `frontend/ui.js:60` 狀態資料、`:70` UiState | Alert、Button、標準載入圖示及共用狀態頁組合 | 中；八種狀態、錯誤代碼、banner 單按鈕／整頁雙按鈕、loading 無動作；圖示全換 Lucide |
| `frontend/ui-kit.html:8`、`:19` 展示迴圈；`frontend/ui-kit.js:16` | 遷移後元件展示頁 | 中；保留六種狀態及雙主題對照；hover／focus 固定樣式不能取代真實鍵盤與指標驗收 |

## 圖示完整清單（第一方業務介面與展示頁）

以下包含條件分支與 JS 動態文字；同列多個行號表示每處皆須處理。Lucide 名稱是意圖建議，實際匯出名稱／圖形於導入時核實。掃描範圍為 `frontend/*.html`、`*.js`、`*.css`（包含 ui.js 與 ui-kit）；測試斷言與第三方 Vue／Swagger 發行檔不作產品圖示遷移。

| 位置 | 現況 | 建議 Lucide |
| --- | --- | --- |
| `frontend/index.html:15`、`:33` | ＋ 新增／新增文件狀態 | Plus |
| `frontend/index.html:16` | 搜尋 placeholder 的 ⌕ | Search（放在輸入框旁，placeholder 留文字） |
| `frontend/index.html:23`、`:28` | ‹ 返回 | ChevronLeft |
| `frontend/index.html:45` | ☑／□ 門市選取 | SquareCheck／Square；若遷移 Checkbox 採套件勾選語意 |
| `frontend/index.html:65` | ⌂、▾ 門市切換 | Store、ChevronDown |
| `frontend/index.html:72` | 自繪 path：schedule／workers，映射還含 types／demand | CalendarDays、Users、Clock、ChartNoAxesColumn |
| `frontend/index.html:75` | ⇄／♧／▤／▦／⚙：申請、假勤、工時、多店、設定 | ArrowLeftRight、CalendarOff、ChartColumn、PanelsTopLeft、Settings |
| `frontend/index.html:76` | 自繪時鐘與長條 path | Clock、ChartNoAxesColumn |
| `frontend/index.html:86`、`:122`；`frontend/login.html:18` | ◐ 切換主題 | Moon／Sun（依實際主題） |
| `frontend/index.html:98` | ☰ 選單 | Menu |
| `frontend/index.html:103`、`:165`、`:194`、`:223`；`frontend/app.js:163` | ✓ 儲存／排滿／完整需求 | Check／CircleCheck；拆開圖示與狀態文字 |
| `frontend/index.html:161` | 自繪三角驚嘆號 path | TriangleAlert |
| `frontend/index.html:196`、`:198` | ＋ 補人／請假、✕ 移除請假 | Plus、X |
| `frontend/index.html:397` | ▦ 班表、✓ 審核／申請、▤ 報表／時段、≡ 更多／我的 | CalendarDays、ClipboardCheck、ChartColumn／Clock、Menu／User（依角色） |
| `frontend/index.html:400` | ✕ 關閉候選 | X |
| `frontend/login.html:44` | ⚠ 登入錯誤（可由系統呈現 Emoji 風格） | TriangleAlert |
| `frontend/404.html:14` | ? 問號裝飾 | CircleHelp |
| `frontend/app.js:86` | 無姓名時頭像 fallback ＋ | UserRound；正常姓名首字保留 |

展示／共用元件補充清單（每列包含所有動態分支）：

| 位置 | 現況 | 建議 Lucide |
| --- | --- | --- |
| `frontend/ui.js:4`、`:63` | ◌ 載入 | LoaderCircle |
| `frontend/ui.js:10` | ⌕ 搜尋 | Search |
| `frontend/ui.js:28` | 無姓名時 ？頭像備援 | UserRound；正常姓名首字保留 |
| `frontend/ui.js:43`～`:49`，`:53` 渲染 | 七組自繪 SVG：班表、員工、申請、假勤、報表、多店、設定 | 依序 CalendarDays、Users、ArrowLeftRight、CalendarOff、ChartColumn、Store、Settings |
| `frontend/ui.js:53` | ⌂ 門市、▾ 展開 | Store、ChevronDown |
| `frontend/ui.js:57`～`:58` | 管理者 ▦／✓／▤／≡；店員 ▦／⇄／◷／◉ | CalendarDays／ClipboardCheck／ChartColumn／Menu；CalendarDays／ArrowLeftRight／Clock／UserRound |
| `frontend/ui.js:61`～`:68`，`:72` 渲染 | ⌁ 離線、◇ 空白、◌ 載入、◷ 逾時、？404、！500、⊘403、⚒維護 | WifiOff、Inbox、LoaderCircle、Clock、CircleHelp、CircleAlert、ShieldBan、Wrench |
| `frontend/ui-kit.html:10` | ≡ 圖示按鈕 | Menu |
| `frontend/ui-kit.html:13` | ！同名／缺人、◷請假、✓完成 | TriangleAlert、Clock、Check |

品牌例外：`frontend/index.html:15`、`:64`、`frontend/login.html:21`、`frontend/404.html:13` 的三條橫槓 Logo SVG 可保留。非品牌自繪 SVG 包含 `index.html:72`、`:76`、`:161`，以及 `ui.js:42`～`:49` 的七組導覽路徑（`:53` 渲染），均須遷移；展示頁維護符號 ⚒ 亦可能呈現 Emoji。

一般文案的「·／・」分隔、「—」缺值、「…」等待與 `frontend/app.js:186`、`:197` 的「→」異動前後關係不是 Icon，不需替換成圖示；不得機械式取代所有標點。覆蓋率分段、色票、技能條及狀態圓點為資料視覺化，不是模擬 Icon，但顏色、尺寸仍須走 token。原生 select／date／details 的瀏覽器內建控制符號由標準元件處理。

## 字型、設計變數與視覺債務

- `frontend/tokens.css:3` 宣告 Inter、Noto Sans TC、系統繁中字型備援；Repo 前端無 woff／ttf／otf 檔，也沒有 @font-face，所以尚未自帶 Inter。未發現外部字型服務引用。後續收錄 OFL 字型與授權，定義本地 @font-face、載入與繁中備援；Inter 本身不能涵蓋全部繁中字形。
- `tokens.css` 內色值、字級、間距、陰影是合法來源，不列為違規；`frontend/app.css:8` 已使用 `--ac-font`，前半段多用 token，但 `:652` 起大量覆寫為常數。下方附表由目前 CSS 重新擷取非 token 的色碼／色彩函式、font-size／font 簡寫、border-radius、box-shadow 宣告；0、50%、none、inherit 等保留為語意檢視項，不一概認定需建立新 token。
- 硬編色值集中 `frontend/app.css:697`～`:704` 的八組深淺頭像配色；`:716` 浮層陰影含 rgba。應移至 `--ac-avatar-*`／`--ac-shadow-*`，依兩種主題驗證對比。現有 `--shift-bg`、`--shift-ink` 為 `--ac-*` 的業務別名，應明定僅映射 ac 來源，不能再私設一套值。
- `frontend/app.css:674` 卡片 16px、`:675` 提示 14px、`:685`／`:691` 班格 10px、`:716`／`:723` 浮層與候選 14px 均未走圓角 token；員工頁雖用 `--ac-s4`／`--ac-space-22` 作圓角，語意仍混用間距，宜收斂至專用 `--ac-radius-*`。
- `frontend/app.css:662`、`:663`、`:674`、`:771`、`:920`、`:942` 的陰影雖走 `--ac-lift`，仍有卡片層級過多的品質問題；改成 token 不代表符合第 10 條。未見第一方 CSS 漸層。
- 間距亦有常數，例如 `frontend/app.css:656` gap 10px、`:663` padding 14px／gap 6px、`:675` padding 12px 18px／margin-bottom 16px、`:723` padding／margin 14px、`:769` gap 4px／padding 3px。員工後半段多已 token 化；全站仍需按工作流程統一密度。
- Icon 尺寸／筆畫 `frontend/index.html:72`、`:76`（18px／1.8）、`:161`（20px／2）寫死，應定義 `--ac-icon-*` 與共用包裝。Logo 尺寸例外只限品牌，不免除排版一致性。
- 字重、行高、互動狀態也需整理：`frontend/app.css:653` font-weight 600、`:661` min-height 44px、`:900` opacity 1!important、`:914` disabled 覆寫，以及 `:915`／`:916` 相關欄位狀態應與共用元件 token 對齊。固定欄寬／斷點是佈局條件，需區別於設計尺度，不宜直接全數機械替換。

- SHIFT-S067 已在 `frontend/tokens.css:146` 起補齊字級、圓角、字重、行高、焦點與對話框陰影；這些是合法來源，不能再說缺少這些尺度。`ui.css` 色彩皆引用 tokens，但 `:8`～`:9` 的 inset 陰影結構仍硬編；`:26` 圓形 50%、`:39` dialog 留白 32px、`:53` 展示格寬 280px、`:86` 狀態圖示 80px 等尺寸仍需判讀。`:92` 以字級 token 兼作 Icon 尺寸，尚缺專用 Icon 尺度；`ui.js:53` 的 SVG 20px／筆畫 1.5 也寫死。

### 非 token 視覺宣告逐行索引

以下依目前 `app.css` 與 `ui.css` 逐行重建；只列非純 token 的色彩、字級／font 簡寫、圓角、陰影宣告。間距代表例已列於上方，佈局斷點不當作色彩／字級債務。零值、透明、繼承與圓形比例需判讀語意。

| 位置 | 宣告 |
| --- | --- |
| `frontend/app.css:8` | `font: 400 var(--ac-f16) / 1.6 var(--ac-font)` |
| `frontend/app.css:17` | `font: inherit` |
| `frontend/app.css:652` | `font-size: 14px` |
| `frontend/app.css:653` | `border-radius: 10px` |
| `frontend/app.css:656` | `font-size: 20px` |
| `frontend/app.css:661` | `font-size: 15px; border-radius: 10px` |
| `frontend/app.css:663` | `border-radius: 12px` |
| `frontend/app.css:664` | `font-size: 12px` |
| `frontend/app.css:665` | `font-size: 26px` |
| `frontend/app.css:666` | `border-radius: 3px` |
| `frontend/app.css:672` | `font-size: 13px` |
| `frontend/app.css:674` | `border-radius: 16px` |
| `frontend/app.css:675` | `border-radius: 14px` |
| `frontend/app.css:683` | `border-radius: 0` |
| `frontend/app.css:685` | `border-radius: 10px` |
| `frontend/app.css:689` | `font-size: 18px` |
| `frontend/app.css:691` | `border-radius: 10px; font-size: 14px` |
| `frontend/app.css:692` | `font-size: 12px` |
| `frontend/app.css:695` | `font-size: 12px` |
| `frontend/app.css:696` | `border-radius: 50%` |
| `frontend/app.css:697` | `background: #ECEAFB; color: #2E3A8C` |
| `frontend/app.css:698` | `background: #FFF0C2; color: #6E4A00` |
| `frontend/app.css:699` | `background: #D9F2E3; color: #1D6B45` |
| `frontend/app.css:700` | `background: #FCE4EE; color: #9D2257` |
| `frontend/app.css:701` | `background: #2E3350; color: #C9C3FB` |
| `frontend/app.css:702` | `background: #3A2F12; color: #FFD978` |
| `frontend/app.css:703` | `background: #173326; color: #8FDDB0` |
| `frontend/app.css:704` | `background: #3A1E2C; color: #F7A8C8` |
| `frontend/app.css:705` | `font-size: 11px; border-radius: 4px` |
| `frontend/app.css:707` | `border-radius: 2px` |
| `frontend/app.css:710` | `font-size: 13px` |
| `frontend/app.css:711` | `border-radius: 10px; font-size: 13px` |
| `frontend/app.css:712` | `border-radius: 10px` |
| `frontend/app.css:713` | `font-size: 13px` |
| `frontend/app.css:716` | `border-radius: 14px; box-shadow: 0 12px 32px rgba(15,23,42,.18)` |
| `frontend/app.css:720` | `font-size: 20px` |
| `frontend/app.css:721` | `font-size: 13px` |
| `frontend/app.css:723` | `border-radius: 14px` |
| `frontend/app.css:724` | `font-size: 12px` |
| `frontend/app.css:726` | `font-size: 12px` |
| `frontend/app.css:733` | `border-radius: 0` |
| `frontend/app.css:744` | `font-size: 24px` |
| `frontend/app.css:769` | `border-radius: 10px` |
| `frontend/app.css:772` | `border-radius: 10px` |
| `frontend/app.css:774` | `border-radius: 10px` |
| `frontend/app.css:776` | `font-size: 12px` |
| `frontend/app.css:779` | `border-radius: 50%` |
| `frontend/app.css:780` | `border-radius: 8px; font-size: 13px` |
| `frontend/app.css:781` | `border-radius: 50%; font-size: 10px` |
| `frontend/app.css:784` | `border-radius: 8px; font-size: 13px` |
| `frontend/app.css:787` | `border-radius: 10px` |
| `frontend/app.css:788` | `border-radius: 8px; font-size: 12px` |
| `frontend/app.css:790` | `font-size: 12px` |
| `frontend/app.css:791` | `border-radius: 4px; font-size: 12px` |
| `frontend/app.css:792` | `font-size: 12px` |
| `frontend/app.css:793` | `font-size: 13px` |
| `frontend/app.css:801` | `font-size: 12px` |
| `frontend/app.css:815` | `font-size: 13px` |
| `frontend/app.css:816` | `font-size: 13px` |
| `frontend/app.css:819` | `font-size: 14px` |
| `frontend/app.css:820` | `font-size: 12px` |
| `frontend/app.css:824` | `font-size: 12px` |
| `frontend/app.css:825` | `border-radius: 8px` |
| `frontend/app.css:830` | `font-size: 11px` |
| `frontend/app.css:840` | `font-size: 12px; border-radius: 8px` |
| `frontend/app.css:843` | `border-radius: 12px; font-size: 14px` |
| `frontend/app.css:859` | `border-radius: 14px` |
| `frontend/app.css:872` | `font-size: 12px` |
| `frontend/app.css:892` | `border-radius: 16px; font-size: 32px` |
| `frontend/app.css:895` | `border-radius: 10px` |
| `frontend/app.css:899` | `font-size: 13px` |
| `frontend/app.css:900` | `font-size: 15px` |
| `frontend/app.css:901` | `font-size: 11px` |
| `frontend/app.css:902` | `font-size: 14px` |
| `frontend/app.css:908` | `font-size: 24px` |
| `frontend/app.css:909` | `font-size: 22px` |
| `frontend/app.css:910` | `font-size: 15px` |
| `frontend/app.css:912` | `font-size: 12px` |
| `frontend/app.css:913` | `font-size: 14px` |
| `frontend/app.css:919` | `font-size: 12px` |
| `frontend/app.css:921` | `font-size: 12px` |
| `frontend/app.css:924` | `border-radius: 0!important` |
| `frontend/app.css:926` | `border-radius: 50%; font-size: 14px` |
| `frontend/app.css:930` | `font-size: 14px` |
| `frontend/app.css:934` | `font-size: 13px` |
| `frontend/app.css:935` | `font-size: 15px` |
| `frontend/app.css:936` | `font-size: 22px` |
| `frontend/app.css:938` | `font-size: 15px` |
| `frontend/app.css:941` | `font-size: 12px` |
| `frontend/app.css:943` | `border-radius: 0; font-size: 15px` |
| `frontend/app.css:948` | `font-size: 13px` |
| `frontend/app.css:949` | `font-size: 15px` |
| `frontend/app.css:953` | `font-size: 13px` |
| `frontend/app.css:954` | `font-size: 12px` |
| `frontend/app.css:956` | `font-size: 13px` |
| `frontend/app.css:958` | `font-size: 14px` |
| `frontend/app.css:959` | `font-size: 13px` |
| `frontend/app.css:966` | `font-size: 13px` |
| `frontend/app.css:970` | `font-size: 12px` |
| `frontend/app.css:990` | `font-size: 17px; font-size: 12px` |
| `frontend/app.css:991` | `box-shadow: none` |
| `frontend/app.css:996` | `font-size: 17px; font-size: 13px` |
| `frontend/app.css:998` | `font-size: 14px` |
| `frontend/app.css:999` | `font-size: 16px!important` |
| `frontend/app.css:1002` | `font-size: 16px` |
| `frontend/app.css:1003` | `font-size: 11px` |
| `frontend/app.css:1013` | `font-size: 19px; font-size: 13px` |
| `frontend/app.css:1015` | `font-size: 14px` |
| `frontend/app.css:1016` | `font-size: 12px` |
| `frontend/app.css:1018` | `font-size: 17px` |
| `frontend/app.css:1049` | `font-size: 12px` |
| `frontend/app.css:1056` | `font-size: 24px` |
| `frontend/app.css:1060` | `font-size: 12px` |
| `frontend/app.css:1067` | `font-size: 18px` |
| `frontend/ui.css:4` | `font: inherit` |
| `frontend/ui.css:8` | `box-shadow: inset 0 0 0 2px var(--ac-brand-text)` |
| `frontend/ui.css:9` | `box-shadow: inset 0 0 0 2px var(--ac-on-primary)` |
| `frontend/ui.css:20` | `border-radius: 0` |
| `frontend/ui.css:26` | `border-radius: 50%` |
| `frontend/ui.css:82` | `border-radius: 0` |
| `frontend/ui.css:84` | `box-shadow: none` |
| `frontend/ui.css:85` | `box-shadow: none` |

## Vite 遷移影響範圍

| 範圍與位置 | 後續需調整與驗收 |
| --- | --- |
| `backend/app/main.py:35`、`:39`、`:43` | 首頁改供建置產物；app.js 與直接提供 node_modules 的 vue.js 改為 Vite assets。定義建置目錄、雜湊資產、MIME 與快取策略；保留登入防護 |
| `backend/app/main.py:110`～`:128` | tokens.css、app.css、schedule-model.js、demo.js、theme.js 目前各有 FileResponse；配合 bundling／public 資產調整，不留下引用失效路由 |
| `backend/app/auth_http.py:82`、`backend/app/main.py:187` | login.html、404.html 改為多入口或明定獨立資產策略；保留登入重新導向、非 API HTML 404 與 API JSON 錯誤分流，不能用 SPA fallback 吞掉 API 404 |
| `frontend/dev-ui.mjs:4`、`:13` | 現為 loopback 8167 的獨立白名單展示伺服器；Vite 後保留展示入口的開發限制，避免隨產品開放；目前 FastAPI 未提供 ui-kit／ui.js／ui.css |
| `frontend/index.html:12`、`frontend/app.js:62`；`frontend/ui-kit.html:8` | in-DOM 範本可遷至 Vue SFC；模組 `/vue.js` 匯入改套件匯入；保留事件、響應式、hash 四頁與角色分支。展示頁自閉合解析回歸案例應改測新編譯入口 |
| `frontend/tests/redesign.test.mjs`、`staff.test.mjs`、`login.test.mjs`、`ui.test.mjs` | 多處直接讀 HTML／CSS 或檢查 SVG 路徑、文字符號；應改測遷移後可觀察行為與標準元件輸出。ui.test 目前特別要求自繪 SVG 尺寸與手機文字符號，必須同步改，不以維持舊斷言阻擋規範落實 |
| `backend/tests/test_scheduling_http.py:17`、`:21`、`test_not_found.py:15`、`test_api_contract.py:18` | 更新靜態資產可用性與頁面路由排除清單；保留未登入／viewer 權限及 API 契約回歸 |
| `frontend/acceptance/staff.mjs:19`、`:27` | 現用 mock API 及原始檔白名單，含 node_modules Vue；需能載入 build／Vite 產物，保留員工儲存、篩選與手機深淺色驗收 |
| `frontend/acceptance/ui-foundation.mjs:15`～`:20`、`:37` | 目前攔截原始展示檔；需更新資產入口。側欄 allTextContents 仍期待舊文字符號，與目前 SVG 程式不一致，須先修正驗收預期，再驗新 Lucide；本輪不修改腳本，也未執行瀏覽器 |
| `frontend/acceptance/scheduling.mjs:27`、`:101`、`:106` | 真後端登入／示範資料／求解流程需保留；含舊 dashboard 路徑預期，遷移時核對 hash 正規化與導覽；以隔離測試服務驗證，勿對日常資料執行重設 |
| `frontend/package.json:9`、`Dockerfile:2`、`:15`、`.github/workflows/framework.yml:32` | 目前僅 npm test、無 build；Docker 直接複製原始前端及 Vue。後續加入經核准建置工具、CI build、映像複製 dist 與靜態路由整合測試；README 啟動／測試說明亦需同步 |

## 分批工單建議與先決條件

以下是建議範圍，未另行配置編號，也未實作：

1. **Vite 遷移工單**：先由本人核准新增依賴並核實相容性／授權／大小（本輪禁止連外，未核實 `@lucide/vue` 實際套件識別）。建立多入口、dist 供應、CI／Docker 與展示頁開發隔離；先維持 API、排班及員工業務行為。影響登入、404、所有靜態資產與驗收腳本，屬高風險整合回歸。
2. **設計來源與字型工單**：沿用已合併 tokens，移除硬編頭像色、圓角／字級／陰影，補 Icon 尺度與自帶 Inter／OFL；讓 Tailwind 與 shadcn 主題映射到 `--ac-*`。可先整理 token 對應文件，實作依 Vite 與套件核准。驗深淺色、對比、字型離線與繁中字形；降低陰影與卡片密度需逐頁審閱。
3. **共用標準元件及展示頁工單**：依核准的 shadcn-vue／Reka UI 替換 ui.js 的 12 個自刻元件，集中包裝；同步 Lucide 原始圖形與展示頁全部符號，改掉要求舊 SVG／字元的測試。先通過展示的六狀態、雙主題、鍵盤、dialog 焦點與手機驗收，再讓業務頁重用。過渡期只能維護必要既有行為，不新增自刻基礎元件。
4. **低耦合頁面與外殼工單**：登入、404、導航、提示列、班別及需求共用標準元件／Lucide。先決條件為標準元件可用；特別測試登入失敗聚焦／429、manager／viewer、離線重試、自動儲存、刪班別連動與改起始日清空需求。登入與需求會影響既有業務資料，不能只做截圖比對。
5. **員工頁工單**：分割檢視、表單／Tabs／文件 Dialog、篩選與手機返回統一元件，保留高效率平面群組。依賴標準元件與 API 回歸；特別測試固定編號／同名、跨分頁驗證、快速選取過期回應、停用防護、dirty 取消、保存後工作區同步。不得把薪資、通知、簽署或完整自助授權當成已有功能。
6. **週班表與補人流程工單**：最後處理複雜矩陣、Popover／Sheet、請假與暫排，保留表格密度與列印。依賴前述元件及外殼；特別測試求解、無解／逾時、缺額、候選資格／排序、每天一班與每週上限、暫排清除確認、請假排除、viewer 唯讀與深淺色手機。暫排／請假目前頁面內狀態，不得宣稱已串接持久化。

## 本輪驗證

`cd frontend && npm test`：70 通過、0 失敗；兩項工程規範檢查皆通過。`package.json` 沒有 build 指令，本輪無可執行的前端建置，不將此列為建置通過。未安裝套件、未啟動瀏覽器或執行後端測試；此文件的品質評估以靜態程式為準，不取代人工驗收。
