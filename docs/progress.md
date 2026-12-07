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
