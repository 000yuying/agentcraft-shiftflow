# SHIFT-S065 錯誤頁前端交接

供派工者、審查者及人工驗收使用。四種靜態錯誤頁已提供可審查版本；請依下列指令驗證，並確認待決事項。本紀錄不代表人工驗收或發布完成。

日期：2026-12-21。工作分支 `feat/SHIFT-S065-error-pages-frontend`，起點 `6e60ab1`；開工時工作樹乾淨。只修改本工作樹，未 commit、push、切換分支、合併、部署或修改 Portal。後端、API、相依與鎖定檔均未變更。

## 開工前核對與落差

已讀 AGENTS.md、README.md、docs/engineering.md、docs/progress.md、唯讀工單，以及快照架構三文件、程式設計原則、前端語言指南、品質關卡及跨專案管理規範。根目錄沒有 `.codegraph/`，依規則未使用 CodeGraph。

設計來源為派工指定設計資料夾的 `SFStatesA.dc.html`（電腦四頁）、`SFStatesMobileB.dc.html`（手機 404／500／403）、`SFStatesMobileC.dc.html`（手機維護）。另核對 StatesB／MobileA 的狀態範圍，未納入離線、登入逾時等其他工單。已讀各稿 light／dark 色彩分支及版面定義；未宣稱已以瀏覽器渲染設計稿或完成視覺比對。

| 核對項目 | 程式現況與處理界線 |
| --- | --- |
| 工單狀態仍為待規劃 | 本次以使用者明確派工實作，不修改 Portal 索引 |
| 四種錯誤頁 | 原本只有登入卡片樣式的 404；後端只對非 API、Accept 為 HTML 的 404 提供該頁 |
| 500／403／維護入口 | 尚無提供新 HTML 的後端路由或例外處理；本輪僅交付靜態檔，不攔截 API、不將所有失敗導向錯誤頁 |
| 事件編號與通知 | 沒有事件編號、工程團隊通知或資料保存確認，未填入設計稿範例，也不保證資料未遺失 |
| 403 身分與申請 | 沒有多店總部權限、聯絡人與申請流程；不放範例姓名或員編，申請按鈕停用並說明 |
| 維護資訊 | 沒有時段、剩餘時間、進度或公告來源；不填示意數字，公告按鈕停用並說明 |
| 手機離線班表／打卡 | 沒有離線下載及打卡暫存流程，下載班表按鈕停用並說明 |
| 品牌與圖示 | 重用既有 tokens、Logo、自帶 Inter、Lucide 授權節點；不複製設計工具的瀏覽器框與手機狀態列 |
| 型別與建置 | package.json 只有 test，沒有 TypeScript、typecheck 或 build 工具；未新增依賴或自行導入工具 |

以上落差已在修改前回報。缺資料的停用及說明依使用者明確指示實作；對設計稿要求的完整文案、功能與角色分版不自行宣稱符合。

## 本輪實作

- `frontend/404.html`：品牌頂列、72px 圖示、標題說明、班表返回及上一頁。沿用既有已測試文案；只有來源同源且存在歷史紀錄才返回，直接進入或外站來源回 `/`。
- `frontend/500.html`：錯誤說明、重新整理及回首頁；重試僅重新載入頁面，不重送求解／儲存請求。
- `frontend/403.html`：通用權限說明、班表返回、停用權限申請。
- `frontend/maintenance.html`：維護資訊未提供的說明、回首頁重試、停用公告及手機離線班表。
- `frontend/app.css`：限錯誤頁的樣式；電腦中央內容、手機底部滿寬操作，使用既有淺深色 tokens。可操作目標最小 44px，手機按鈕最小 52px；保留焦點外框、語意主標題與停用原因關聯。
- `frontend/tests/error-pages.test.mjs`：新增正常返回、跨站／無來源／無歷史備援、重試及缺資料防杜撰測試。
- `frontend/acceptance/error-pages.mjs`：四種寬度 × 淺深色 × 四頁，驗證溢位、按鈕尺寸、計算文字對比 4.5:1、鍵盤焦點、停用說明、返回與重新整理，可選截圖。使用檔案攔截，不寫入業務資料；不替代真實 HTTP 狀態整合驗證。

## 實測與限制

本機 Node.js v25.8.2／npm 11.11.1，規範快照 0.3.0。

| 指令 | 結果 |
| --- | --- |
| `npm --prefix frontend test` | 83 通過、0 失敗，保留既有 Vue 警告 |
| `node scripts/check-standard.mjs` | 引用一致 |
| `node workspace-packages/engineering-standard/scripts/check.mjs` | 內容與格式通過 |
| `node --check frontend/acceptance/error-pages.mjs` | 語法通過 |
| `node --check frontend/tests/error-pages.test.mjs` | 語法通過 |
| `npm --prefix frontend run typecheck` | 無此指令，未完成型別檢查 |
| `npm --prefix frontend run build` | 無此指令，未完成建置 |
| 瀏覽器腳本 | Chromium 遭沙箱拒絕；沙箱外重試核准請求失敗，未完成 |

測試摘要與重跑指令保留於本文件；原始終端輸出為可重建產物，不納入版控。規範引用一致不代表全部架構或靜態分析通過。未跑後端測試，未修改其程式。沒有專用 secret 掃描工具；人工檢查本輪差異、資產路徑及新增文件，未加入憑證、私人絕對路徑或個資；不宣稱零洩漏保證。

## 派工者瀏覽器驗證

前置：執行環境已有 Playwright 及相容 Chromium。以 Repo 根目錄執行，不需啟動服務：

```sh
node frontend/acceptance/error-pages.mjs
```

若 Playwright 位於既有外部工具環境，指定模組絕對位置；截圖選填且請放 Repo 外：

```sh
PLAYWRIGHT_MODULE="<既有 Playwright 的 index.mjs 絕對位置>" \
SHIFT_ERROR_SCREENSHOTS="/tmp/shift-s065-screenshots" \
node frontend/acceptance/error-pages.mjs
```

預期輸出 8 組尺寸／主題通過；任一斷言失敗須修正再重跑，不降低門檻。人工另外核對設計稿、長文與觸控、螢幕閱讀器、200% 縮放及實際 404 狀態。靜態預覽可在 `frontend/` 使用環境既有靜態伺服器，開啟四個 HTML；這只驗證畫面，不代表後端已提供新頁面。

## 待本人決定，相關部分停止

1. 完整設計稿文案與角色版本：選項一為審閱目前依真實能力提供的通用說明與停用狀態，適合現有 API；選項二為等事件、聯絡人、維護及離線契約備齊再做完整設計稿版本，功能較完整但需後續工單。建議一；未將設計稿一致性標為通過，不繼續做角色分版或填補資料。
2. 型別／建置關卡：選項一為另派前端工具鏈工單後補驗，保持本輪不加依賴；選項二為由本人提供現有工具及核准指令再跑，可能需要補環境。建議一；本輪不新增工具、不調降門檻、不將語法檢查冒充型別或建置。

後續後端工單須接上 500／403／維護頁的實際回應、資產與狀態碼，且保持 API JSON 契約及既有未儲存資料保護。本任務沒有授權修改後端，未做接線。Portal 不在本次修改範圍，請派工者按此紀錄同步；狀態仍待瀏覽器驗證、本人決策及人工驗收。


## 2026-12-21 驗收腳本修正

保留接手時全部未提交成果；本輪只修正驗收腳本與交接文件，未改四頁 HTML／CSS、相依或後端，未 commit／push。派工者實跑回報：首組四頁截圖完成後，`getByRole('link', { name: '錯誤頁' })` 點擊逾時。這不代表其餘七組尺寸／主題已驗收。

### 根因與修正

問題位於測試入口 fixture：`route.fulfill` 回傳的首頁只有中文 title 與連結，Content-Type 為 `text/html`，沒有 charset 或 HTML meta 宣告。字串雖以 UTF-8 傳送，Chromium 沒有可靠編碼宣告，可能以其他編碼解讀，中文可存取名稱便不再是「錯誤頁」。實際四頁皆已有 `<meta charset="utf-8">`，此逾時沒有指出產品頁的返回邏輯有錯。本輪未能以 Chromium 重現或驗證修正，根因判斷依 fixture 與瀏覽器編碼規則，仍以派工者重跑為準。

所有攔截 HTML 現明確回傳 `text/html; charset=utf-8`；入口另加 meta 宣告、doctype 及語系。加入 `document.characterSet === 'UTF-8'`，保留中文精確定位，沒有延長 timeout 或改用 CSS 避開中文斷言。

### 逐步核對其餘斷言（程式核對，非 Chromium 通過紀錄）

| 步驟 | 核對結果與本輪補強 |
| --- | --- |
| 資產與外觀 | 攔截四頁、深層 404、CSS、theme.js 與既有字型路徑；改用 context.route，讓新增分頁也受相同攔截。沿用 addInitScript 設定 localStorage，等待 dataset.theme 與 document.fonts.ready 後才量測。 |
| 標題及溢位 | 保留各頁唯一主標題精確比對及 scrollWidth 不超過 innerWidth；四尺寸 1440／1024／768／390、淺深色共 32 頁均須重跑。 |
| 觸控與停用 | 可見按鈕／連結至少 44px；依現有 600px 斷點，手機高度須達 52px。停用控制項除了 aria-describedby，還核對說明非空且可見；隱藏的電腦離線按鈕不量測。 |
| 對比 | 保留 4.5:1 門檻，從瀏覽器 computed style 找最近不透明底色，涵蓋標題、說明、代碼與可見按鈕。現有文字與底色 tokens 為不透明色，沒有半透明疊色或漸層需合成；此計算只驗文字對比，不代表完整無障礙驗收。 |
| 鍵盤 | 原本只按一次 Tab；改逐一驗證所有可見且未停用操作的焦點順序、focus-visible 與非零 outline，停用按鈕須略過。與目前 HTML 順序及共用 focus-visible 規則一致。 |
| 截圖 | 繼續只透過 `SHIFT_ERROR_SCREENSHOTS` 選填輸出，沒有預設寫入 Repo；完整通過時應有 32 張。 |
| 500 重試 | 點擊前先註冊 load 等待，避免漏接重新載入；另核對仍在 /500.html 且標題正確。所有攔截請求須為 GET，禁止驗收送出寫入請求；這不替代真實後端整合。 |
| 各頁首頁操作 | 四頁皆有唯一 `.error-actions a`，點擊後等待首頁導覽完成。未與 404 上一頁功能混用。 |
| 直接進入 | 新增獨立分頁，核對深層入口實際回傳 404 且 document.referrer 為空，點回上一頁應回首頁；之後關閉分頁。 |
| 站外來源 | 保留 referer 覆寫並先核對 document.referrer，再點回上一頁等待首頁 load。同一分頁有歷史，仍不可回站外來源。 |
| 同源返回 | 改從獨立 /return-source 點中文連結，等待 /404.html load，核對真實 document.referrer，再返回 /return-source 並確認中文入口連結存在。原本來源是首頁，即使頁面一律 location.assign('/') 也會誤通過；新案例可辨別真正 history.back。 |
| 執行期錯誤 | 原頁與直接進入分頁皆收集 pageerror，最後須為空；任何斷言失敗皆中止，不宣稱該組通過。 |

### 本輪實際驗證與交接

- `npm --prefix frontend test`：83 通過、0 失敗，仍有既有 Vue 元件警告。
- `node --check frontend/acceptance/error-pages.mjs` 與 `node --check frontend/tests/error-pages.test.mjs`：通過。
- `node scripts/check-standard.mjs` 與 `node workspace-packages/engineering-standard/scripts/check.mjs`：通過。
- `git diff --check`：通過。未新增型別或建置工具，先前未定義 script 的限制仍在。
- 本輪依已知沙箱限制未執行 Chromium，也未新增截圖；請派工者用前述 `SHIFT_ERROR_SCREENSHOTS` 指令重跑，預期八組成功訊息與 32 張截圖。靜態逐項核對不能當作瀏覽器驗收通過。

`docs/ai/evidence/` 原本僅有本任務兩個未追蹤的可重建終端日誌，沒有需要版控的產品資產或固定測試輸入，已移除目錄及失效連結；以本文件保存結果、限制及重跑指令，截圖與原始輸出請保存在 Repo 外。未新增全域忽略規則，以免遮蔽未來其他任務需要保存的證據。

Portal workspace-management 全域索引超出本工作樹可寫範圍，未修改；請派工者同步本節：腳本已修正、單元 83／83、Chromium 待重跑，仍未完成人工驗收或發布。

## 派工者驗收（2026-12-21）

83 項單元測試與瀏覽器檢查通過。未驗證：部署環境實際觸發各錯誤碼。
