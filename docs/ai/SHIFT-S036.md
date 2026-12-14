# SHIFT-S036：員工資料與職別、技能設定（後端）

這份文件供本人審查及 SHIFT-S037 串接員工畫面，說明資料、轉換、API、實測與尚待決定事項。沿用 FastAPI／Pydantic／本機 SQLite，不新增套件；不修改前端、工程規範快照或設計稿。

- 日期：2026-12-14；分支：`feat/SHIFT-S036-staff-profile`。
- 狀態：實作完成，待 Code Review 與本人驗收；未 commit、推送、合併或部署。
- 任務編號沿用 Portal 已登記的 SHIFT-S036；前置 SHIFT-S015，前端接續 SHIFT-S037。
- 已讀：AGENTS、README、專案進度、唯讀 `docs/engineering.md`、鎖定快照的架構／分層／模組／Python／跨專案規範、SHIFT-S015 設計規格第 3、4 節，以及本人指定的 SFStaff、SFStaffMobile 兩份唯讀畫板。

## 畫板資料與操作清單（SHIFT-S037）

| 畫面／操作 | 所需資料與本次支援 | 串接方式或界線 |
| --- | --- | --- |
| 員工名單、新增、選取、搜尋 | 姓名、固定編號、職別、技能、僱用類型、App 狀態、可上班門市 | GET／POST `/api/staff`，GET `/api/staff/{code}`；搜尋姓名、編號、手機末三碼 |
| 全部／正職／兼職／邀請中數量與篩選 | 全部 items 與篩選後 total | `employment_type`、`account_status` 篩選；各分類數量可由未篩選名單計算，包含停用資料 |
| 同名提醒、頭像、第二行身分 | name、code、role、employment_type、home_store | 姓名可重複；用 code 比對，頭像及同名提醒由前端計算，不用顯示文字識別 |
| 職別按鈕、僱用類型 | role、employment_type | PUT `/api/staff/{code}` 完整保存；畫板「職別決定權限」文案不適用，本次明確不採用 |
| 技能點選循環、熟練度分段、手機我的技能 | skills：技能名稱 → 四級中文值 | 未具備、學習中、可獨立、可帶人；缺少技能鍵視為未具備。選項見 `/api/staff/options` |
| 基本資料編輯 | 姓名、系統產生且不可修改的編號、到職日、手機、電子郵件、緊急聯絡人及電話 | 聯絡欄位皆選填，可為 null；不收集身分證字號或薪資金額，額外欄位會被拒絕 |
| 證照與文件、手機查看同意書狀態 | 文件名稱、分類、狀態、有效期限、簽署日期 | 只保存中繼資料，沒有檔案、上傳、下載或電子簽署流程；「查看」目前僅能顯示狀態與日期 |
| 可上班門市勾選、主店、跨店支援標示 | home_store、available_stores | options.stores 彙整已記錄的門市；可先輸入示範名稱。距離、門市位置、組織清單與跨店調度另案，不能顯示虛構的真實距離 |
| 工時設定 | weekly_hours_limit、monthly_overtime_limit，保留舊 max／types／days | 小時欄位僅記錄；求解仍只用每週班數、班別、星期。畫板薪資金額與換算時薪不提供 |
| App 邀請狀態、最後登入 | account_status、account_username、last_login_at | 帳號連結選填，必須明確指定既有帳號；不按姓名或手機自動配對；登入成功才記錄真實時間，沒有資料顯示未知 |
| 停用／恢復帳號 | account_status=disabled／active | 明確連結的帳號停用時撤銷所有工作階段並禁止登入；恢復需重新登入。不可停用目前登入者自己或最後一個可登入的 manager；拒絕時回 422 與中文 error，整筆不寫入。未連結帳號僅保存狀態，不建立登入帳號 |
| 不參與排班 | active=false | 清除工作區過期結果、求解時無可用班別；與登入帳號停用是兩個獨立設定 |
| 異動紀錄 | UTC 時間、操作者登入帳號、異動欄位、設定修改前後值 | GET `/api/staff/{code}/history`，新到舊。聯絡資料、姓名、連結帳號只列欄位名稱，不複製值到歷史；職別、技能、文件、門市等設定提供 changes |
| 儲存／成功／失敗／重試 | 201／200 與 401、403、404、413、422、429 | 新增回 201；完整 PUT 重送相同資料不新增異動紀錄；失敗不寫入半套員工資料或工作區 |
| 員工手機「我的資料」、更換手機、通知設定、登出 | 同一份資料模型、notification_channels、既有登出 API | 本次員工詳細資料 API 僅既有 manager 可讀寫；viewer 自助資料與帳號身分關聯授權另案，不把整份聯絡資料開放給 viewer |
| 儀表板、審核、報表、可上班時段、班表導覽 | 既有流程與其他工單 | 不新增這些流程；既有頁面與登出維持原 API |

## 資料模型與責任

`staff.py` 管理員工契約、編號、轉換及資料交易；`staff_http.py` 處理 HTTP 邊界；`workspace.py` 保留排班草稿驗證與純求解輸入轉換；`auth.py` 保留帳密及工作階段，只增加明確連結帳號的停用檢查與最後登入時間。OR-Tools 核心不依賴員工資料庫或 Request。

SQLite 沿用 `SHIFTFLOW_AUTH_DB`，增加：

- `staff(code PRIMARY KEY, data JSON文字)`：固定編號及完整員工資料。姓名非唯一；可刪除工作區列，但保留員工資料與編號，並設 active=false，避免重用。
- `staff_history(id, code, at, actor, fields, changes)`：追加異動；沒有更新／刪除歷史的 API。
- 原 `workspace.data.workers[]` 保存 `code、name、max、types、days`，其餘員工欄位以 staff 為權威；新前端須依 code 合併，不可用姓名 join。
- 原 `workspace.result` 與可對應的 `schedules.payload/result` 使用編號保存。職別／技能／聯絡資料修改保留結果；排班條件或 active 修改清除工作區結果。舊 `schedules` 是獨立保存的歷史契約，不當成新的有效工作區結果。

編號格式 `E-001` 起，超過 999 後自然擴充位數，最多六位數。由系統配發，單一 SQLite `BEGIN IMMEDIATE` 交易中取現存最大編號加一，不按姓名產生，不回收編號。新增 body 的 code 請省略或傳 null，更新可省略或帶相同 code；不能指定其他編號。

技能名稱最多 30 個，預設八種為收銀、咖啡、外場、開店、關店、夜班、廚房、教育訓練；可記錄其他名稱。門市最多 30 個，主店若有填寫，必須包含在可上班門市內；文件最多 30 筆且名稱不可重複。

文件 kind 為 certificate／consent／document；status 為 missing／pending／valid／expired／signed／unsigned。日期以 `YYYY-MM-DD` 保存；不自動判斷到期或變更排班資格。通知方式 app／sms／email 只記錄偏好。last_login_at 為伺服器管理，輸入值忽略。

## 舊資料轉換與相容規則

1. 首次讀取工作區、員工資料或排班時，在 SQLite 交易內依舊 workers 原順序配置編號，未填職別、技能、聯絡及門市者保持未知／空值，不從姓名猜測。轉換建立「系統轉換」歷史。
2. 已有 code 不重新配發；已建立 staff 不重複建立歷史。工作區結果的 worker_ids 同步轉換。轉換失敗或後續同交易驗證失敗，整筆回復；測試直接植入舊 SQLite JSON 驗證重跑結果一致。
3. 獨立保存的 schedules 只有全部 workers.id 可明確對應此次姓名映射時才整份轉換；外部識別、不相關舊班表保持原樣，避免誤認人員。不建立請假資料表，本專案原本沒有持久化請假資料。
4. `/api/workspace`、`/api/schedules/solve`、`/api/schedules/save`、`/api/schedules/latest` 預設 `identity=name`，維持既有介面的四欄員工與姓名格式結果。伺服器內部用編號求解及保存，回應再映射；同名時提供唯一「姓名（編號）」相容顯示，極長名稱截短，若顯示碰撞則改用編號。
5. SHIFT-S037 一律帶 `identity=code` 讀寫與求解，結果、指派、候選及新請假的 worker_id 用 code。工作區更新已知員工必須帶 code；新員工先 POST staff。員工的顯示姓名與職別從 staff 取得。
6. 舊介面傳回的四欄更新只修改排班欄位，合併保留完整職別、技能及聯絡資料。未變更姓名以舊相容名稱對應；名單總數相同且只有一筆名稱改變時，視為單筆改名並保留編號；同次多筆無法辨識的改名拒絕 422，避免猜測。舊介面先刪除後新增才視為不同員工；新介面不可採用名單位置識別。
7. 舊前端請假在頁面記憶體、worker_id 原為姓名；預設相容回應仍使用該姓名，因此原有請假排除及留空邏輯不需修改。切換新介面時，以當次舊工作區相容名稱對照 code 轉換頁面暫存請假；不明或非唯一對應必須提示，不可套到同名者。沒有既存伺服器請假可搬移；未新增請假流程或宣稱伺服器會自動排除請假。
8. 公開示範重置會一併清除 staff／history 再建立舊版示範工作區，下次讀取確定性配號；一般工作區清空不清除編號歷史。沒有變更示範帳密或前端示範資料。

## API 操作方式

先沿用既有登入 API 取得 Cookie，從 `/api/auth/me` 取得 CSRF，寫入時帶 `X-CSRF-Token`。新員工端點讀寫都要求既有 manager；viewer 仍可查看不含聯絡資料的工作區。每次 body 上限 128 KiB，寫入沿用每 IP 每分鐘 60 次限流；無登入 401、權限／CSRF／來源錯誤 403、資源不存在 404、格式或引用錯誤 422，失敗不回傳輸入的聯絡資料。

最小建立 body（POST `/api/staff`）：

```json
{"name":"虛構示範員工","max":5,"types":[],"days":[0,1,2,3,4],"phone":null}
```

空工作區新增員工會建立起始週 `2026-12-07`、空班別與需求的草稿；有既存工作區則沿用其日期。`types` 必須引用既有班別。讀取完整員工後修改所需欄位，再 PUT 原 code 路徑；這是完整取代，不是 PATCH，省略的選填欄位回預設值。工作區仍採原本最後寫入為準，未新增多人版本衝突控制。

OpenAPI 位於 `backend/contracts/openapi.json`，本機 `/docs` 讀取同一檔案。異動涵蓋全部六個員工端點與既有工作區／求解識別參數，契約測試核對實際路由及員工欄位。

## 另案與需本人確認事項

這些事項不阻擋目前資料記錄與本機測試，但不能由 SHIFT-S037 當成已完成流程：

- **職別與授權**：畫板寫「職別決定權限」，本次依本人指示不採用；修改店長／正職／兼職不更新 users.role。是否新增「員工只能看自己的資料」與其他角色規則，另行核准。
- **帳號連結與停用**：沒有自動連結、邀請發送、簡訊驗證或手機登入。本人須確認示範員工要連結哪個既有帳號；沒有連結只能存狀態。系統拒絕停用目前登入者自己連結的帳號，亦拒絕停用最後一個可登入的 manager；已停用的 manager 不算可登入，未連結員工的 manager 仍計入。
- **多店**：本次只保存門市名稱、主店及可上班門市；門市識別、距離、總部多店總覽與跨店調度另案，不加入多租戶隔離。
- **證照及夜間同意書**：不做文件簽署、檔案保存、到期通知或「未簽署不得排晚班」限制。是否將證照、技能與門市加入求解，需另訂需求與測試。
- **工時／薪資**：工時上限只記錄；不收集薪資金額、不計算薪資／加班／年資特休，也不宣稱勞動法規符合性。畫板月薪、時薪與加班金額欄位應由後續工單決定。
- **通知、手機我的資料、請假與人工指派**：只記通知偏好及邀請狀態；通知發送、個人自助編輯、持久化請假、核准與手動班表保存皆屬後續工單。
- **舊介面改名限制**：確認上述單筆改名語意；新的固定編號 API 可消除這項舊契約限制。開著舊頁面時不要同時在其他介面改名／新增同名者，以免頁面內尚未保存的姓名型請假無法對應；改版應將所有頁面內識別一起切為 code。

## 驗證證據

使用工作空間既有 Python 隔離環境，沒有安裝後端套件。此 worktree 原缺少 Vue，已以 `npm --prefix frontend ci --offline --ignore-scripts` 安裝既有鎖定套件，未修改套件或鎖檔。

- 後端 `python -m pytest -q -k 'not postgresql_migration_and_transaction and not database_unavailable_is_503_without_private_details'`：111 通過、2 排除。涵蓋真實 SQLite 轉換重跑、同名、改名、四級技能、搜尋、文件、資料回復、授權、CSRF、來源、大小限制、停用撤銷及重新登入、並行新增固定編號、舊求解與保存相容、異動前後值、OpenAPI 契約。
- 前端 `npm --prefix frontend test`：38 通過，包含既有請假、候選排除、同名識別及頁面流程；未修改前端檔案。
- 語法 `python -m compileall -q backend/app`、兩項工程規範一致性檢查通過。這些不代表完成全產品架構／靜態分析。
- 首次全後端執行有 PostgreSQL 未設定 DATABASE_URL、缺 Vue 及測試限流狀態互相污染；Vue 與測試隔離已修正並重跑。兩項 PostgreSQL 整合測試沒有可用的專用資料庫設定，未列通過。既有 telemetry／httpx 棄用提醒仍在。
- 本輪未做真實瀏覽器、人工驗收、遠端 CI 或部署。最後差異與敏感資料檢查結果另於交接補記。

Portal 全域索引須同步為「本機驗證通過／待整體驗收」，工單維持待 Code Review；不可標為已完成人工驗收。Portal 在本 worktree 可寫範圍外，實際同步結果於最後交接補記。

### 最後交接結果

最後重跑仍為後端 111 通過、2 排除；`git diff --check` 與兩項工程規範檢查通過。本次 13 個異動檔案獨立執行 `gitleaks dir` 無命中，backend 目錄掃描亦無命中；初次掃描因多位置參數造成範圍擴及整個 Repo，命中的是未修改 `workspace-packages/engineering-standard/standard.json` 內文件雜湊，已確認不屬於憑證。人工檢視差異，未新增憑證、身分證字號、薪資金額、環境檔、資料庫或私人絕對路徑；測試聯絡資料為明顯虛構值。

Portal 未更新：已準備只更新既有 SHIFT-S036 的 state／portfolio／工單摘要之同步腳本，但 Portal 超出沙箱可寫範圍，工具提權回覆 `approval request failed`，沒有取得寫入授權，也沒有執行同步。接手者須在允許寫入 Portal 的環境同步本段實測摘要，再執行全域進度產生及一致性檢查；不得將本輪記為已同步。未 commit 或執行任何合併、發布。

### 帳號停用防護補強（2026-12-14）

在既有 BEGIN IMMEDIATE 交易內、撤銷 sessions 前檢查自身與最後可登入管理者限制。新增與更新共用防護，包含同次連結並停用。錯誤沿用 422／error 格式，中文分別為「不可停用目前登入者自己的帳號。」及「不可停用最後一個可登入的管理者帳號。」；其他驗證錯誤保持原訊息。OpenAPI 同步兩個寫入端點的 422 說明。

測試新增自身已連結／同次連結拒絕、無其他管理者／其他管理者已停用拒絕、其他可登入管理者已連結／未連結時允許停用與撤銷工作階段；失敗比較 staff、history、workspace、schedules、sessions 完整快照，確認沒有部分寫入。最後管理者規則另直接走交易測試，避免 HTTP 自身限制先攔截而漏測。

本次後端回歸使用既有隔離環境執行 `python -m pytest -q -k 'not postgresql_migration_and_transaction and not database_unavailable_is_503_without_private_details'`：117 通過、2 排除（未提供 PostgreSQL DATABASE_URL）；既有 telemetry／httpx 棄用提醒仍在。兩項工程規範檢查及 `git diff --check` 通過。未修改其他既有行為、未 commit。Portal 全域索引仍待可寫入環境同步，本次僅更新 Repo 內進度與交接。
