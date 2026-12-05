# STD-S001：共用工程規範獨立化
更新：2026-12-05；工具：Codex。

## 目的與範圍
讓 PM、工程師與 AI Agent 從獨立 Repo 維護同一套規範，引用專案可在單獨 checkout 後自行驗證。沿用 STD-S001 與 PORTAL-S007 基準，保留既有 0.1.0 內容。

## 驗收條件
獨立套件可執行 npm run check；Portal 與 Office 使用本機版本快照且校驗通過；同步工具拒絕覆蓋自行修改的文件與符號連結；私人遠端屬於 000yuying，提交與 PR 可追溯。

## 分支與實作
從空白 develop 基準 9b26815 建立 feat/STD-S001-independent-standard。套件升為 0.1.1，新增快照同步、可攜校驗器、測試及 CI，核心工程規範與 PR 範本雜湊保持不變。所有遠端預設私人，合併與發布仍待人工確認。

## 驗證與交接
GitHub API 已確認登入帳號為 000yuying（個人帳號）；Packagist HTTPS 回傳 200。npm run check 通過 6 項測試：保留的 3 項 PR 格式測試，以及 3 項快照、拒絕覆蓋與符號連結測試。來源內容依 standard.json 雜湊驗證。

遠端與 CI 實際結果另由全域 STD-S001 紀錄追蹤；尚未合併或發布，分支保護、跨工具自動載入及正式版本標記尚未驗收。跨專案總表仍由 Portal 的 workspace-management 管理。
