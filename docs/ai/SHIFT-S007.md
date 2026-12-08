# SHIFT-S007：面試作品 README

日期：2026-12-08。任務編號由本人派工指定；分支：feat/SHIFT-S007-readme。開工時 Git 工作目錄乾淨。

## 變更

- README 改為作品說明，包含目的、功能、技術棧、六項附實作路徑的技術亮點、截圖預留、啟動、測試、限制與開發方式。
- 原 README 逐字保留於 docs/development-log.md；前置註解標記歷史內容與原文路徑基準，避免將舊操作方式當作目前行為。
- 核對 backend/.env.example、local_config、serve、account_cli、求解核心、工作區模型、驗證與授權、前端儲存及人力提示、套件鎖與 GitHub Actions。明列 SQLite 與 PostgreSQL 用途差異、無解與未確定差異，以及尚無公平性與法規限制。
- 截圖只預留 docs/images/schedule.png，未建立圖片；僅修改文件，未安裝套件。

## 驗證

- `node scripts/check-standard.mjs`：通過，工程規範引用 0.3.0 一致。
- `node workspace-packages/engineering-standard/scripts/check.mjs`：通過，內容與格式檢查通過。
- `git diff --check`：通過。
- 原 README 保留內容與 Git HEAD 版本比對一致。
- 本輪為文件修改，未重跑產品測試、瀏覽器、Docker 或遠端 CI；規範檢查不代表產品全面驗收。

## 交接

未嘗試 commit，未推送、合併或發布。建議 commit 訊息：`docs(SHIFT-S007): 將 README 改寫為面試作品說明並保留開發紀錄`。

Portal 全域進度位於本 Repo 及本次可寫範圍外，未修改；待派工者依本文件同步 ShiftFlow 的 SHIFT-S007 文件交付索引，不將文件完成視為產品驗收完成。截圖與人工內容審查待本人處理。
