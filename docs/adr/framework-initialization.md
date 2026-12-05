# SHIFT-S002：主要框架初始化決策

用途：讓接手者了解本次採用方向、如何確認版本，以及哪些驗收尚未完成。日期：2026-12-05。

## 人工指定與歷史關係
依 FastAPI 官方最小應用模式建立 backend，採 SQLAlchemy 與 Alembic 管理資料結構，不以啟動時 create_all 取代 Migration。
本決策取代先前「候選框架排序」；舊試作與待選型紀錄保留為歷史，不再代表目前授權。未因 Beta 改用其他框架。

## 實際版本與來源
FastAPI 0.165.1、SQLAlchemy 2.1.10、OR-Tools 9.15.6755、Alembic 1.20.1、psycopg 3.3.9、Python 3.12.8、PostgreSQL 18.3。官方來源：[安裝與發布文件](https://fastapi.tiangolo.com/tutorial/first-steps/)。版本鎖由既有 composer.lock、backend/go.mod／go.sum、Cargo.lock、Gradle 版本目錄或 requirements.lock.txt 追溯，依專案實際檔案為準。

## 本機證據
PostgreSQL 0001 Migration、3 項 HTTP／交易回復／失敗不洩漏資訊測試通過；本機 /health 與 /ready 皆 HTTP 200，原有 OR-Tools 3 項試作保留。
只使用合成資料；PostgreSQL 18.3-alpine 驗證容器限本機 loopback 連線，非正式部署。

## 限制與下一步
Dockerfile 已建立，映像建置尚未驗證；本機套件有 telemetry 與 httpx 介面的棄用提醒，功能測試仍通過，後續升級需重新驗證。
Go／Rust 首次官方初始化在連結或產生 archive 時遭遇 No space left on device；清理本輪暫存快取後重跑成功，未以此作為變更框架的理由。此機磁碟剩餘空間偏低，安裝 Android SDK 或建置其他大型產物前需先確認容量。
不合併待審分支、不發布或公開 Repository；CI Workflow 存在不等於目前 Commit 的遠端執行已通過。

## 授權與依賴追溯
FastAPI、SQLAlchemy、Alembic 為 MIT，OR-Tools 為 Apache-2.0，psycopg 為 LGPL-3.0-only；版本與授權已讀取安裝套件 metadata，未將不同授權統稱 MIT。官方來源分別為 fastapi.tiangolo.com、docs.sqlalchemy.org、developers.google.com/optimization、alembic.sqlalchemy.org、psycopg.org。
