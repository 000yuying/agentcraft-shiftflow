# 共用工程規範套件入口
所有文件、Commit 與 PR 使用繁體中文及臺灣用語，讓非工程背景人員、PM、初級工程師與 AI Agent 看懂目的與操作。
先讀 README.md、docs/engineering.md、docs/progress.md 與指定任務。PR 固定五段式且第一段以使用者故事開頭。Repo 預設私人，不寫入憑證或私密資料。
修改前檢查 Git 狀態，不覆寫未提交內容；平行寫入須使用獨立 worktree。Commit 使用實際任務編號，人工確認才能合併或發布。必要檢查為 npm run check，沒有實際執行的結果不可填通過。
此套件不負責維護全域進度；任務交接另同步全域管理的同一任務編號。

架構／業務規則修改先讀 docs/architecture/architecture-principles.md、layering-rules.md、module-boundaries.md 與 docs/coding/coding-principles.md，再讀對應 language-guides；品質與驗收依 docs/quality/quality-gates.md、architecture-testing.md、code-review-checklist.md。優先簡單且足夠的設計，禁止只為展示模式建立空殼抽象。

跨專案管理依 docs/quality/portfolio-management.md；L0 了解任務，L1 讀必要規範，L2 才深入相關程式與證據，不要求每次讀完整工作空間。
