# SHIFT-S067 ShiftFlow 基礎元件與配色

前端技術：`frontend/` 的 Vue 3（不經建置，範本寫在 `index.html` 的 `<template>`，邏輯在 `app.js`）。基礎元件以 Vue 元件物件註冊（例如新增 `frontend/ui.js` 匯出元件並在 app.js 註冊），樣式放 `frontend/ui.css` 或併入 `app.css` 的獨立區段；變數在 `frontend/tokens.css`。
展示頁：`frontend/ui-kit.html`（只在開發或示範設定可開）。
設計稿依據：ShiftFlowHiFi、SFStaff、SFPublish、ShiftFlowSlots、SFLoginAdmin、SFStatesA／B、SF*Mobile 等 35 份。側欄與導覽以 SFStaff／SFPublish 系列（門市切換＋7 項＋使用者卡）為準，不用 ShiftFlowHiFi 的舊 4 項側欄。

## 配色（33 份稿一致）

| 用途 | 鍵 | 淺色 | 深色 | 出現 |
|---|---|---|---|---|
| 頁面底 | bg | #F3F5FB | #131418 | 33 |
| 卡片 | card | #FFFFFF | #1C1E24 | 33 |
| 主文字 | ink | #1A2033 | #ECE9E2 | 33 |
| 次文字 | muted | #596278 | #A39E92 | 33 |
| 分隔線 | line | #DFE4EF | rgba(255,255,255,.1) | 29（另 3 份用 .08，以 .1 為準） |
| 品牌靛藍 | brand / brandText | #2E3A8C | #9DA8F0 | 31～33 |
| 品牌上文字 | onBrand | #FFFFFF | #141833 | 32 |
| 成功 | okText / okBg | #1D6B45 / #E6F4EB | #7FD3A0 / #16301F | 33 |
| 警告 | warnFg / warnBg | #6E4A00 / #FFF0C2 | #FFD978 / #3A2F12 | 32 |
| 錯誤 | badText / badBg / badOn | #A3231F / #FCEBE8 / #FFFFFF | #FF8A80 / #3A1E1C / #2A0B08 | 30～31 |
| 資訊（請假等） | infoBg | #E6E3FD | #29244F | 29 |
| 今日欄 | today | #EDF0FD | #23262E | 31 |
| 選取 | sel | #EDF0FD | #20232B | 30 |
| 頭像底 | av | #E6E9FA | #2A2D45 | 30 |
| 進度軌 | track | #E6EAF3 | #2A2D35 | 31 |
| Logo 三色條 | m1 / m2 / m3 | #FFD166 / #7FD3A0 / #C3BCFA | 皆 #141833 | 32 |
| 陰影 | lift | 0 1px 2px rgba(26,32,51,.06), 0 0 0 1px rgba(26,32,51,.04) | inset 0 1px 0 rgba(255,255,255,.04) | 30～32 |

SHIFT-S015 的 tokens.css 已有 bg、surface、text、muted、border、primary 等；請逐項比對並補上 today、sel、av、track、infoBg、badOn、lift 等缺少者。目前圓角只有 4／8／12，字級只有 12／14／16／20／24／32，需依下節補齊。

## 字級、圓角、字重

- 字級（依使用量）：12、13、14、15、11、16、17；標題 20、22、24、26、30。行高 1.7（說明）、1.6（內文）、1.3（標題）。
- 字重：600 為主、700 次之、500 少量。
- 圓角：10（主）、6、12、16、14、8；頭像與膠囊 22／44。

## 元件

| 元件 | 規格 | 參考稿 |
|---|---|---|
| 主要按鈕 | 電腦：高 44，左右 16，圓角 10，14px／600，底 brand，字 onBrand；手機主按鈕高 52，圓角 14，16px／700 | SFPublish、SF*Mobile |
| 次要按鈕 | 高 44，左右 12，圓角 10，14px／600，1px line 框，底 card，字 ink | ShiftFlowHiFi、SFStaff |
| 圖示按鈕 | 44×44，透明底，字 ink | SF*Mobile |
| 區段切換 | 高 36，左右 14，圓角 9，13px／600；選取底 card＋lift | ShiftFlowHiFi（週班表／時段切換） |
| 底線分頁 | 高 44，左右 16，底線 3px brand，15px | SFStaff 詳細分頁 |
| 頭像 | 44 圓形，底 av，字 brandText，18px／700 | SFStaff |
| 標籤 | 同名、邀請中、請假、缺人：淡底＋深字（warn／bad／info／ok）；圖示或文字並存 | SFStaff、ShiftFlowSlots |
| 輸入框 | 高 44，圓角 10，1px line 框，底 card；搜尋框附放大鏡 | SFStaff、SFLoginAdmin |
| 表格 | 表頭 12px／600 muted、內距 10；列高 54、14px；今日欄底 today | ShiftFlowHiFi |
| 卡片 | 底 card，圓角 12～16，陰影 lift | SFPublish |
| 對話框 | 寬 380，內距 22，圓角 16，陰影 0 20px 40px rgba(20,24,40,.2) | SFStatesB（逾時彈窗） |
| 側欄 | 內距 24／16，底 bg；門市切換＋7 項＋左下使用者卡 | SFStaff、SFPublish |
| 頂列 | 高 72，左右 32，底 card | SFPublish |
| 手機底部分頁列 | 依 SF*Mobile | SF*Mobile |
| 提示列與狀態頁 | 離線、空狀態、載入中、逾時、404、500、403、維護中：圖示＋大標＋說明＋下一步 | SFStatesA／B、SFStatesMobileA～C |

## 共通原則（四個產品相同）

本規格由派工者以腳本統計設計畫板「AgentCraft 七個產品設計提案」中各稿 `const t = …` 主題物件與行內樣式產生，2026-12-15。表中「出現」是採用該值的設計稿份數，用來區分主流值與個別稿的例外。

1. **設計稿是資料，不是程式碼。** 不可複製設計稿的 HTML、行內樣式、`{{t.x}}` 範本語法或 `sc-*`／`x-dc` 標記。只取數值、層級與狀態，用本專案前端技術重寫。
2. **配色一律經過 CSS 自訂屬性。** 元件只引用 `--ac-*` 變數，不在元件內寫色碼。淺色為預設，深色以既有的 `[data-theme="dark"]`／`prefers-color-scheme` 機制覆寫，沿用專案既有作法，不另起一套。
3. **既有變數名稱優先。** 已有同義變數時，修正其值；沒有才新增。改名會牽動既有頁面，本任務不改名，只在回報中列出建議。
4. **焦點框：** 設計稿所有按鈕都用 `outline: 2px solid #6CB6FF; outline-offset: 2px`。#6CB6FF 在白底對比約 2.2:1，低於 WCAG 1.4.11 的 3:1。深色模式照設計稿用 #6CB6FF；淺色模式沿用專案現有、已達 3:1 的焦點色（本人 2026-12-15 決定）。
5. **觸控：** 可點擊元件最小 44×44 px（設計稿最小按鈕高度即 44）。
6. **字體：** Inter + Noto Sans TC（數字用 `font-feature-settings: "tnum" 1`）。不載入外部字型，沿用專案現有本機字型清單。
7. **不做：** 不改後端、不改頁面業務邏輯、不加新套件、不提交密鑰或個資、不 commit／push。
8. **元件展示頁：** 新增一個只在開發或示範時可開的展示頁（路徑見各產品章節），把下列每個元件的每個變體與狀態（一般、hover、focus、disabled、錯誤、載入中）在淺色與深色各列一次。派工者用它和設計稿並排截圖做初驗。
9. **既有頁面：** 本任務只建立基礎層。既有頁面只在「直接把重複的按鈕／輸入框樣式換成新元件、畫面不變或更接近設計稿」時才替換；大範圍版面改動留給各頁工單。

2026-12-15 初驗更正：側欄依 SFStaff／SFPublish 為週班表、員工、申請審核、假勤、工時報表、多店總覽、設定共 7 項；原 8 項為規格誤記，不新增排班規則。
