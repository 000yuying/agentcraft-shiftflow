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

## SHIFT-S005 週班表介面（2026-12-07）

完成週班表、摘要、員工／班別管理、需求矩陣、深淺色及登入頁樣式；保留既有求解與授權契約。示範 12 人／21 班真實求解 feasible，42 人次。模型測試 4 通過；後端指定資料庫環境後 32 通過、1 項既有 PostgreSQL 連線遭禁止。瀏覽器／axe／人工驗收未執行；未提交、合併或部署。Portal 全域進度因僅限本 worktree，留待派工者同步。詳見 [交接紀錄](ai/SHIFT-S005.md)。

## SHIFT-S005 第二輪修正（2026-12-07）

恢復前端可維護排版，加入搜尋與本週上限、獨立儀表板人力／工作量、緊湊週班表、登入樣式及手機抽屜／平板側欄。前端 5 項通過；後端指定環境 32 通過、1 項既有 PostgreSQL 連線遭禁止；JS 語法、Vue 樣板、規範及差異檢查通過。本輪真實瀏覽器未重跑；上一輪 Chromium 通過由派工者提供。未提交、推送或發布；Portal 因可寫範圍限制留待派工者同步。詳見 [第二輪紀錄](ai/SHIFT-S005.md)。


## SHIFT-S005 第三輪修正（2026-12-07）

修正週班表輔助文字造成的整頁溢出、手機本週標籤與底列固定欄、平板帳號省略及頂列同列排版；驗收腳本補上三種寬度的可行班表與儀表板溢出斷言。前端 5 項測試、JS 語法、兩項規範一致性與差異檢查通過；本輪真實 Chromium／截圖未重跑。未提交或推送；Portal 超出可寫範圍，留待派工者同步。詳見 [第三輪紀錄](ai/SHIFT-S005.md)。


## SHIFT-S005 登入與 Swagger 追加修正（2026-12-07）

改為帳號＋IP 組合鎖定及每分鐘 20 次失敗 IP 上限，固定期限不延長；429 提供等待秒數與 Retry-After。登入錯誤使用 danger 提示框，補非 JSON 備援及表單 POST。Swagger UI 改用本地 5.36.0 資產，production 文件回 404；同步 OpenAPI 雙向路由契約與工程規範 0.3.0。後端 37 通過、1 項既有 PostgreSQL 測試因沙箱連線受阻；前端 7 通過、規範引用測試 11 通過，兩項規範檢查通過。未重跑真實瀏覽器；未提交或發布，Portal 全域進度待派工者同步。完整清單與命令見 [交接紀錄](ai/SHIFT-S005.md)。


## SHIFT-S005 第五輪班別色票（2026-12-08）

完成五色色票 radio、班別列表色塊、週班表共同色彩對應及含時段圖例；保留 early／mid／late。前端 9 項測試、十組深淺色 AA 對比度、Vue 樣板、JS 語法及兩項規範檢查通過。build script 不存在，瀏覽器因缺少 Playwright 未執行；後端未修改且未重跑。檢視者自訂色彩仍受既有契約限制；Portal 索引因可寫範圍留待派工者同步。本地提交遭共用 Git index.lock 寫入權限阻擋，提權請求亦未能送出，修改保留未提交；未推送、合併或發布；詳見 [第五輪紀錄](ai/SHIFT-S005.md)。

## SHIFT-S005 第六輪操作流程（2026-12-08）

新增共用 SQLite 工作區 GET／PUT、空白／不可行草稿保存、0.8 秒自動儲存與重試／離頁提示；週班表產生結果自動保存，管理者與檢視者同結果、色彩與圖例。四頁導覽、摘要整併、逐頁空狀態、示範取代確認及白話缺額引導已實作，舊 localStorage 僅供確認匯入。既有 schedules 保留。

後端 55 通過、1 項既有 PostgreSQL 連線遭沙箱禁止；前端 14 通過（含色票 AA），示範真實求解 42 人次；Postman lint 三請求 0 錯誤／警告、規範引用測試 11 通過、兩項規範檢查與 Vue 樣板通過。瀏覽器以既有 Chromium 啟動遭沙箱拒絕，驗收腳本已更新但尚未完成實際旅程／axe／人工驗收；沙箱外重試請求未能送出。Portal 更新同樣受範圍及核准請求失敗限制，待派工者同步。未推送、合併、開 PR 或發布；完整證據與限制見 [第六輪紀錄](ai/SHIFT-S005.md)。

第六輪本地提交：git add 建立共用 index.lock 遭沙箱拒絕；提權請求回覆 approval request failed，未進入 commit。修改完整保留未暫存，待派工者於允許寫入 Git 的環境完成本地提交。

## SHIFT-S006 本機環境埠號（2026-12-08）

分支 feat/SHIFT-S006-local-port，起點 2926621。新增無相依的 APP_PORT 設定與 Python 啟動腳本，預設 8110、程序環境優先於 backend/.env；Origin 僅限設定埠號 loopback 且同來源，保留 CSRF。驗收 URL 共用 Python 設定，移除 Postman／Docker／HTTP 請求舊埠號。README、範例環境檔與契約同步。

後端 68 通過、1 項既有 PostgreSQL 連線遭沙箱禁止；前端 17 通過、spike 3 通過、規範測試 11 通過、兩項規範檢查及 Postman lint 通過。預設與自訂埠實際監聽均遭沙箱拒絕；Playwright 未安裝、Docker socket 遭拒；提權請求未能送出。前端未提供 build／型別檢查腳本，未將其列為通過。Portal 全域同步及提交結果見 [SHIFT-S006 交接](ai/SHIFT-S006.md)。未推送、合併、開 PR 或發布。

## SHIFT-S007 面試作品 README（2026-12-08）

依本人派工登記 SHIFT-S007，於既有獨立分支 feat/SHIFT-S007-readme 重寫作品介紹；核對求解、工作區、授權、前端、契約、啟動設定與 CI 實作。原 README 逐字保留於 docs/development-log.md，並標記歷史資訊；未改程式碼、測試、設定或套件，未產生圖片。兩項既有規範檢查與 git diff --check 通過；本輪未重跑產品測試、瀏覽器或遠端 CI。未嘗試 commit，未推送、合併或發布。Portal 全域進度超出本次 Repo 文件修改範圍及可寫範圍，未更新，留待派工者同步。詳見 [SHIFT-S007 交接](ai/SHIFT-S007.md)。

## SHIFT-S008 README 新手友善版（2026-12-11）

README 改為「使用說明（新手友善版）」，以目前程式查證啟動指令、8110 埠號、成功訊息、路由、角色權限與登入限制；保留「為什麼做這個」與畫面截圖。SHIFT-S007 版 README 保留於開發紀錄。暫時埠 8191 實際啟動確認成功訊息後關閉；前端 17 通過、後端 67 通過／2 項 PostgreSQL 測試因未提供 DATABASE_URL 失敗、spike 與兩項規範檢查、git diff --check 通過。未修改程式，未 commit 或推送。詳見 [SHIFT-S008](ai/SHIFT-S008.md)。

## SHIFT-S010 登入頁帳號說明（2026-12-12）

依本人派工登記 SHIFT-S010，於 feat/SHIFT-S010-login-help 補管理者帳號及重設說明；登入失敗保留帳號、清空密碼，區分帳密錯誤／請求太頻繁／伺服器無回應，沿用 role="alert" 並聚焦密碼欄。前端單元測試 18 通過，兩項規範檢查與 git diff --check 通過；專案無 typecheck／build 指令。瀏覽器／E2E、資料庫整合與截圖依模式 B 未跑，390px 與螢幕閱讀器實際驗收待規劃 AI／本人執行。未 commit、push、合併或發布；Portal 全域索引超出本輪範圍，待派工者同步。詳見 [SHIFT-S010 交接](ai/SHIFT-S010.md)。

## SHIFT-S013 公開示範模式（2026-12-13）

比照 FlowERP、MiniMarket 做公開示範站：`GET /api/demo`、登入頁示範帳號卡與每頁示範提示、`--demo-reset` 重置（含先排好的示範班表）、TRUSTED_PROXIES 依真實訪客 IP 限流、寫入每 IP 每分鐘 60 次、`SHIFTFLOW_PUBLIC_URL` 核對 Origin。另修正原本映像不含前端頁面、服務只聽 127.0.0.1 兩個部署阻礙，新增 release.yml。後端 79 通過（2 項需 PostgreSQL 未跑）、前端 20 通過，容器實測重置、登入與畫面。詳見 [SHIFT-S013](ai/SHIFT-S013.md)。

## SHIFT-S014 改版後截圖與預覽影片（2026-12-13）

SHIFT-S012 介面改版合併後重拍 README 週班表截圖（docs/images/schedule.png，1440×900 淺色），並另產生 Portal 用的三張截圖與預覽影片（不收錄於本 Repo）。全部以隔離的暫存帳號資料庫、虛構帳號與「載入示範資料」拍攝，未修改程式。詳見 [SHIFT-S014](ai/SHIFT-S014.md)。

## SHIFT-S015 前端改版（2026-12-13）

依本人核准的高保真畫板改版週班表：冷調藍白（淺色預設）／炭灰深色配色、定案 Logo、缺人警示、每日覆蓋率分段、「未排班次」列與可補人選抽屜。規格與對比度實算見 [SHIFT-S015 規格](design/SHIFT-S015-frontend-redesign.md)；員工編號、同名並存與補人保存需改後端契約，本任務不做。詳見 [SHIFT-S015](ai/SHIFT-S015.md)。

## SHIFT-S015 前端改版實作（2026-12-13）

已實作新品牌與班表、缺額覆蓋率、補人抽屜與頁面內暫排，以及本人追加的時段檢視與頁面內請假（已核准移出留空位、待審標示、候選排除）。前端 34 項 Node 測試通過、工程規範引用一致；以模擬 API 的 Playwright 抽查 1440／1024／390 寬度與深淺色畫面。既有 API 契約不變；員工編號、請假 API、補人保存需改後端，列於規格「這次不做」。真實後端串接、鍵盤與列印仍待人工驗收。詳見 [任務紀錄](ai/SHIFT-S015.md)。
