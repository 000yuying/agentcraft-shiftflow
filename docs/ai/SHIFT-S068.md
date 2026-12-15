# SHIFT-S068 UI 元件與圖示規範及現況盤點

日期：2026-12-15；本紀錄取代上一輪中斷的半成品敘述。本輪只改文件，待本人審閱。

## 續作基準與結果

沿用 `feat/SHIFT-S068-ui-guidelines`，HEAD `98c2a16b1c0d1b83cfbf8cc5e3699aa280fe7ddd`，已含 PR #17 的 SHIFT-S067 基礎元件合併。開工 Git 狀態為 AGENTS.md 已修改，docs/ai/SHIFT-S068.md 與 docs/design/ui-inventory.md 未追蹤；並非乾淨工作樹。保留前輪 AGENTS 新增段落，重寫盤點及本交接，progress 僅於檔尾追加本工單。沒有切分支或重新配置編號。Repo 無 `.codegraph/`，採逐檔閱讀及文字搜尋；未連外 fetch，不能宣稱查證遠端即時狀態。

已閱讀 README、progress、現有本工單紀錄與工程規範 portfolio-management，核對目前前端 HTML／JS／CSS、後端 FileResponse、測試與驗收入口。

- 依本人後續決定（UI 規範全文改放共用規範 docs/design/ui-components.md，0.9.0 起），AGENTS.md「UI 元件與圖示規範」改為精簡版：一句引用、四條摘要、技術組合表與過渡規則；不變動既有段落。快照目前 0.3.0，尚無該檔，已註明同步前以共用 Repo 為準。
- 重新核對 docs/design/ui-inventory.md 的頁面、元件、圖示、字型與非 token 視覺宣告；納入 ui.js 12 個自刻元件、七組自繪導航 SVG、手機／狀態文字符號及 ui-kit 淺深色展示，全部列為遷移對象。
- 記錄 Vite 對 FastAPI 靜態／登入／404 路由、獨立展示伺服器、CI／Docker、單元及驗收腳本的影響，列六批建議與業務回歸風險。發現 ui-foundation 驗收仍期待舊側欄文字，與現有 SVG 不符，僅記錄未修程式。
- 指定目標 Tailwind CSS、shadcn-vue／Reka UI、Lucide 與自帶 Inter 尚未導入；既有 tokens 已補齊多種尺度，不能再沿用舊盤點的缺少敘述。產品頁尚未引用展示用共用元件，仍需統一。

## 本輪實際驗證

| 指令 | 結果 |
| --- | --- |
| `cd frontend && npm test` | 退出碼 0；70 通過、0 失敗、0 略過 |
| `node scripts/check-standard.mjs` | 退出碼 0；工程規範引用 0.3.0 一致 |
| `node workspace-packages/engineering-standard/scripts/check.mjs` | 退出碼 0；工程規範 0.3.0 內容與格式通過 |
| `git diff --check` | 通過（含最終文件檢查） |

前端 package.json 只有 test，無 build 指令與建置步驟；未聲稱建置通過。兩項規範檢查未因 AGENTS 新增節出現不一致，未改快照或鎖檔。未執行後端測試、瀏覽器／鍵盤／視覺／無障礙或部署驗收；靜態盤點不取代人工認定。

## 交接與限制

僅 AGENTS.md、docs/design/ui-inventory.md、docs/ai/SHIFT-S068.md 與 docs/progress.md 有文件差異；產品程式、測試、依賴、快照、鎖檔皆未改。未安裝套件、未連外、未切分支、未 commit／push、合併或發布。Lucide 指定套件識別與版本本輪未連外核實，後續新增套件仍須本人核准。

Portal workspace-management 位於本次允許文件範圍與可寫工作目錄之外，未更新；交接者需同步 SHIFT-S068 的文件交付、70 項測試與兩項規範通過、靜態盤點限制及待人工審閱狀態，不標成產品遷移完成。

## 追加修正

- 本人 2026-12-15 追加決定：規範本文只放共用規範，專案不重複。AGENTS.md 段落縮為一句引用加本專案技術選擇，移除重點摘要、技術組合表與過渡規則重述。
