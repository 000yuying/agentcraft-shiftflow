> 本文件保留不同工作階段的歷史。正式技術方向已由人工指定；較早「尚未選型」或工具缺少敘述不代表目前狀態。最新證據以對應 ADR、鎖檔及 Portal 工程盤點的時間／SHA 為準。

# 專案進度

任務：SHIFT-S001；日期：2026-12-05。

本階段建立獨立 Git 與私人遠端，分支使用 main、develop、feat/*、fix/*、hotfix/*。框架、產品功能、部署尚未驗收。

## Repository 初始化驗收
SHIFT-S001：本機與私人遠端、main／develop 已建立並核對一致。分支保護受帳號方案限制；產品功能、框架與部署不列為完成。詳細 SHA 與待辦見 docs/ai/SHIFT-S001.md。

## 第二階段：SHIFT-S002
Python 3.12.8；FastAPI 0.165.1、OR-Tools 9.15.6755 已於隔離環境安裝，3 項試作測試通過。
需求與暫定架構、重跑方式見 [任務紀錄](ai/SHIFT-S002.md)。尚未完成正式產品或框架核准。

## SHIFT-S002 主要框架指定後的實作
FastAPI 0.165.1、SQLAlchemy 2.1.10、OR-Tools 9.15.6755、Alembic 1.20.1、psycopg 3.3.9、Python 3.12.8、PostgreSQL 18.3。PostgreSQL 0001 Migration、3 項 HTTP／交易回復／失敗不洩漏資訊測試通過；本機 /health 與 /ready 皆 HTTP 200，原有 OR-Tools 3 項試作保留。
Dockerfile 已建立，映像建置尚未驗證；本機套件有 telemetry 與 httpx 介面的棄用提醒，功能測試仍通過，後續升級需重新驗證。
詳細決策與限制見 [框架初始化 ADR](adr/framework-initialization.md)。先前待選型內容保留作歷史，本次指定已生效。

## STD-S004：共用品質規範引用
新增 0.2.0 待審快照、版本鎖、Agent 閱讀入口與規範一致性 CI。保留原有試作及 Git 歷史，不把引用文件等同產品架構完成；本專案尚未導入的架構／靜態／覆蓋率檢查仍標為未執行。

## STD-S005 跨專案管理盤點
共用規範採 0.2.1 待審快照，Office 顯示版本化目標、M0～M6 與任務依賴。正式後續任務已登記於本 Repo docs/ai；本輪未展開產品業務功能，未合併或部署。實際 Git／版本／此 HEAD 的 CI 以 Portal workspace-management/repository-audit.json 的盤點時間與 SHA 為準，快照不是即時連線。

## STD-S005 工程能力分配
限制求解與方案比較：L2 技術驗證；尚未整合產品排班流程。能力評估、工程來源與擁有者練習統一於 Portal portfolio.json，由 Office 唯讀呈現；本 Repo 只同步 0.2.1 待審規範，不實作新產品功能。獨立 Debug、模擬面試及人工驗收尚未開始。

## SHIFT-S003 獨立排班流程（2026-12-06）

已新增實際 OR-Tools CLI，輸入人員可用班別／班數上限及日期需求，產生可行班表或明確無解／未確定狀態。11 項核心與 CLI 測試通過；範例實際產生三班安排。未接 UI、資料庫、人工調班或法規檢查；既有 ERP-S003 正式整合前置保留。操作與限制見 backend/README.md，不列為完整 MVP。
