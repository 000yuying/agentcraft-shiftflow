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


## SHIFT-S003 Vue 排班工作台（2026-12-06）

本輪將既有 OR-Tools 核心接上 Vue 3.5.47 操作頁及同來源 POST /api/schedules/solve；不依賴產品資料庫。先在 frontend 執行 npm ci，再在 backend 的既有 Python 隔離環境執行 `uvicorn app.main:app --host 127.0.0.1 --port 8015`，開啟 http://127.0.0.1:8015/，無須帳號。每行輸入班別識別、日期、需求人數，以及人員識別、班數上限、可用班別；按「產生班表」查看實際求解結果。可行時按「保存排班需求」，重新整理後按「載入已保存需求」重新求解。修改需求會清除過期結果；無解或非法輸入不能保存班表。

需求存在此來源瀏覽器 localStorage，不是 PostgreSQL 正式班表。前端 Vue 由鎖定本機 npm 套件提供，無外部 CDN。API 拒絕超過 128 KiB 或跨來源輸入，求解限時沿用兩秒；僅綁定 loopback 使用，不提供公開服務或正式多人權限。

實際驗證：14 項求解核心／HTTP／頁面測試通過（既有 telemetry 與 httpx 棄用提醒仍在）；真實 Chromium 桌面 1440×1000／手機 390×844 各一條操作通過，涵蓋求解、保存重載、修改後清除結果、無解及錯誤提示、無水平溢出。Postman 初始化成功；目前 CLI 無 status 子命令，組織契約／消費者關係未核對。契約見 backend/contracts/openapi.json，可重跑請求見 postman/collections/scheduling。首次 8013 啟動受既有服務占用，改用 8015，不停止其他程序。

尚缺：人工調班驗證、PostgreSQL 正式保存、登入權限、工時／休息／公平性／法規與效能量測；人工驗收、合併及部署未執行。下一步在既有任務補上人工調整及限制重新驗證，再接資料庫保存。

Postman 實際結果：collection lint 一個請求、0 錯誤／0 警告；collection run 對本機真實服務執行一個請求、2 個斷言全部通過，結束碼 0。CLI 未登入，沒有雲端工作區結果；未更新 CLI 或要求登入。

## SHIFT-S004 本機帳號登入（2026-12-07）

已加入 SQLite 持久帳號 CLI、scrypt、登入／登出、八小時 HttpOnly 工作階段、CSRF 與登入失敗限流；排班 API／首頁要求登入，管理者可求解保存，檢視者唯讀最近保存結果。README 提供自行建立帳密與 8015 人工驗收方式。無預設帳密、無新套件、未提交。

新增 13 案例通過；完整 backend pytest 實際為 29 通過、1 失敗（既有 PostgreSQL 連線遭沙箱禁止）。舊 spike 3 通過，規範一致性與語法檢查通過；前端沒有 build script，Docker socket 遭禁止，額外權限請求未能送出。瀏覽器／人工驗收、Docker 建置與完整測試全綠尚待派工者重跑。Portal 更新因僅限本 worktree 留待派工者同步。完整命令及限制見 [SHIFT-S004](ai/SHIFT-S004.md)。
