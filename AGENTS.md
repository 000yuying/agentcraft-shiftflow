# Agent 協作入口
所有文件、Commit 與 PR 使用繁體中文及臺灣用語。先閱讀 README.md、docs/progress.md 與任務紀錄。
修改前檢查 Git 狀態，保留未提交內容。每個 Agent 使用獨立分支與工作目錄。
分支使用 main、develop、feat/*、fix/*、hotfix/*。main 為穩定版本，develop 為開發整合。
Commit 標題包含實際任務編號；新任務先登記唯一編號。人工確認才能合併與發布。
遠端預設私人，不提交憑證、個資、環境檔、資料庫或私人路徑。提交前檢查差異與敏感資料。
每次交接更新本專案進度及 Portal workspace-management 全域進度，不捏造測試或發布結果。

共用架構及品質規範採 workspace-packages/engineering-standard 內的待審版本快照，由 engineering-standard.lock.json 鎖定。設計修改先讀 docs/architecture/architecture-principles.md、layering-rules.md、module-boundaries.md、docs/coding/coding-principles.md 與對應 language-guides（以上路徑相對快照根目錄）。品質關卡見快照 docs/quality/；優先簡單架構、真實測試及可交接性，不建立無用途抽象。
執行 node scripts/check-standard.mjs 與 node workspace-packages/engineering-standard/scripts/check.mjs 核對引用；這只驗證規範一致，不代表本專案已通過全部架構或靜態分析。

跨專案任務、里程碑與資料權威依本 Repo 快照 docs/quality/portfolio-management.md；採 L0／L1／L2 閱讀，先取得本次任務所需資訊，不載入整個工作空間。

## UI 元件與圖示規範

依共用工程規範 docs/design/ui-components.md（0.9.0 起；本專案快照同步前以該 Repo 為準），本人 2026-12-15 制定。本節只列摘要，全文不在此重貼。

1. Icon 全站統一使用 Lucide；禁止自行繪製 SVG、使用 Emoji 或文字符號模擬 Icon，品牌 Logo 可例外。
2. 優先採用成熟元件庫的標準實作，不自行從零實作基礎元件；新增套件須先確認相容性、維護狀態、授權與大小，並經本人核准。
3. 色彩、字級、間距、圓角、Icon 尺寸與深淺色模式以 `--ac-*` 設計變數為唯一來源；字型自帶（Inter，OFL），不連外部字型服務。
4. 管理後台以操作效率、清晰度與一致性為優先，避免處處卡片、漸層背景、大圓角與重陰影；設計畫板「AgentCraft 七個產品設計提案」僅作視覺參考，不搬 HTML。改版先盤點現有 UI（見 docs/design/ui-inventory.md），保留既有業務功能。

ShiftFlow 技術組合（本人指定；目標組合尚未導入）：

| 項目 | 現況／指定方向 |
| --- | --- |
| 後端 | FastAPI（Python），目前以 FileResponse 提供前端檔案 |
| 前端 | Vue 3；目前為 `frontend/index.html` 與 `app.js`，無建置步驟；另開工單遷移 Vite |
| UI 與樣式 | Vite 遷移後採 Tailwind CSS + shadcn-vue（底層 Reka UI） |
| Icon | Lucide（指定 `@lucide/vue`；實際套件識別與相容性於新增前核實並經本人核准） |
| 字型 | 自帶 Inter（OFL） |

過渡規則（Vite 遷移完成前）：不再新增自刻基礎元件；Icon 使用 Lucide 原始 SVG（不得自行改繪路徑）；彈窗使用原生 `dialog`。
