---
task: SHIFT-S071
branch: feat/SHIFT-S071-lucide-fonts
status: 待審查（尚未 commit／push）
based_on: SHIFT-S067 第三輪未提交修改（見 docs/ai/SHIFT-S067.md「圖示與字型修正」）
verified:
  frontend_tests: 73/73 通過
  backend_tests: 117 通過、2 失敗（需 DATABASE_URL 的 PostgreSQL 測試，屬預期）
  check_standard: 通過
  browser: Playwright 1440x1000 與 390x900，淺色與深色，已看圖
open_items:
  - 中文字型（思源黑體）待核准，本輪不加
  - 設計稿無主題切換圖示，已改純文字「深色模式」，請審查者確認
  - 門市可上班勾選框的勾號為控制項狀態標示，設計稿無對應，請確認
  - 展示頁沒有後端路由，正式環境不提供
---

# SHIFT-S071 Lucide 圖示與自帶字型收尾

接手 SHIFT-S067 第三輪未提交修改（UiIcon、Lucide 節點、Inter 字型、`/fonts/inter-latin-wght-normal.woff2` 後端路由與測試、第三方授權說明），本輪補完剩餘項目並驗證。

## 本輪補做
- 移除仍在實際頁面的文字符號：頂列與登入頁的「◐」改為純文字「深色模式」（設計稿沒有此圖示）；側欄「◐ 切換深色模式」改為純文字；員工「門市與薪資」可上班門市的「☑／□」改為 CSS 勾選框，已選時顯示 Lucide check（14px）。
- 員工搜尋框圖示固定 18px，左側留白改用 token，避免與預留文字重疊。
- 載入中 spinner（`loader-circle`）原本沒有動畫，新增 `ui-spin` 旋轉，尊重 `prefers-reduced-motion`；載入中按鈕同樣旋轉。
- 狀態頁圖示底改為圓形（50%）。
- 字型堆疊已無 "Taipei Sans TC"；Inter 為自帶，JetBrains Mono、Fraunces 在 ShiftFlow 未使用，未散布。
- 字型路由與其測試清單（test_api_contract.py、test_scheduling_http.py）由前一輪完成，本輪確認有效。

## 圖示對照
側欄 calendar／users／arrow-right-left／leaf／chart-column／store／settings（20px）；班別 clock、人力需求 chart-column；門市切換 store＋chevron-down；手機管理者 calendar／check／chart-column／menu，店員 calendar／arrow-right-left／clock／user-circle；員工新增 plus、搜尋 search（18px）、返回箭頭；狀態頁 32px、提示列 20px；標籤 14px。品牌 Logo 保留。

## 驗證
- `npm --prefix frontend ci`：0 vulnerabilities；`npm --prefix frontend test`：73 tests、73 pass、0 fail。
- `cd backend && python -m pytest -q`：117 passed、2 failed（test_postgresql_migration_and_transaction、test_database_unavailable_is_503_without_private_details，需 DATABASE_URL）。
- `node scripts/check-standard.mjs` 與 `node workspace-packages/engineering-standard/scripts/check.mjs` 通過；`git diff --check` 通過。
- 程式掃描 index／login／404／ui-kit／app.js／ui.js，無文字符號與 Emoji；非品牌 SVG 均為 Lucide 屬性（由 assets.test.mjs 檢查）。
- Playwright（示範模式，後端 9301、展示頁靜態伺服器 9302，已關閉）：`document.fonts` 顯示 Inter loaded，頁面、字型無 4xx/5xx；spinner 的 transform 隨時間改變；對話框 Esc 關閉且焦點回到「開啟對話框」；Tab 焦點框 2px solid。
- 截圖檢查：登入頁、週班表、員工、人力需求、展示頁（提示列、狀態頁、側欄、手機導覽）在 1440 與 390、淺色與深色均已看過，圖示位置與垂直置中正常。展示頁整頁長圖縮小後無法逐項細看，僅分段檢視狀態頁與導覽。

## 未完成與備註
- 實際頁面為空資料（示範帳號無員工），未截到有資料的班表與員工詳情；「載入示範資料」之後的畫面未檢查。
- 人力需求空狀態中「新增第一個班別」連結與按鈕緊貼（既有問題，未改）。
- 登入頁示範模式公開顯示隨機密碼，截圖含此臨時密碼，僅存於輸出目錄。
- 設計稿無狀態頁，圓形底依共通規則；未逐像素對照。
