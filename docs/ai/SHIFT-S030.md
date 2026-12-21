# SHIFT-S030 後端：發布班表與通知

日期：2026-12-21。分支 `feat/SHIFT-S030-publish-schedule-backend`，基底 `8f95d77`。開工時 Git 工作樹乾淨，沒有 `.codegraph/`。沿用既有獨立工作樹；未 commit／push、合併或部署，沒有新增相依、修改部署或既有測試。

狀態：**部分實作，發布政策受阻**。版本、原子發布與系統內通知核心已實作及隔離驗證，但設計稿要求的發布前阻擋檢查尚無完整資料與規則，**正式 POST 發布目前固定回 409，不寫入版本／通知**。這不是已開放的產品發布流程。已向本人提出檢查範圍問題，交接時尚未收到答案；不得把測試隔離前提視為本人核准。

## 驗收來源與文件核對

已讀 AGENTS、README、既有進度、SHIFT-S018／S036 相關流程、後端 SQLite 初始化與 schedules／workspace／staff／報班實作、OpenAPI、共用快照的架構／分層／模組／Python／品質與跨專案交接規則。以唯讀 `SFPublish.dc.html` 與 `SFPublishMobile.dc.html` 推導資料，不複製設計稿，不改前端。

電腦稿第 45、54–79、110–117 行要求：發布檢查、發布時間、通知對象與誰已讀；手機稿第 30、63–81 行要求：員工通知及確認收到。通知文案中的門市、工時、國定假日、推播／簡訊送達與短網址沒有完整後端支援，本輪不回傳模擬內容。

### 文件落差

以下行號為開工時位置，新增說明後可能位移。

| 文件與行 | 原敘述與實際行為 | 處理 |
| --- | --- | --- |
| `backend/README.md:39,41` | 歷史段寫免登入、localStorage 保存；現行 `auth_http.py` 已要求登入，`auth.py:29,34` 保存 SQLite 工作區與最新班表。 | 本輪在文件頂端補現況及歷史說明，不改寫舊驗證結果。 |
| `README.md:152–157,198` | viewer 查看最近產生班表，沒有發布隔離／版本歷史。程式確實允許所有登入者讀 `/api/workspace` 與 `/api/schedules/latest`；不是「員工僅看已發布」。 | 新增發布後端限制說明；保留既有端點權限，是否改成僅看發布版本列待人決定。 |
| `SFPublish.dc.html:68–69,76,110–117`；`SFPublishMobile.dc.html:63–81` | 設計稿有推播／簡訊、七項檢查、工時／假日、門市及已讀；現行只有單一工作區基本求解，沒有上述完整資料／服務。 | 不假造；僅做系統內紀錄及本人確認收到。正式發布先阻擋，待本人確認檢查範圍。 |

## API 與資料契約

| 方法 | 路徑 | 行為 |
| --- | --- | --- |
| GET | `/api/publications/{week_start}/draft?source=workspace` | manager 取得已保存可行候選、內容修訂值、最新發布版號與未提供檢查；source 必須明確指定。 |
| GET | 同上，`source=saved` | 明確讀既有 `schedules`，不猜測它與工作區哪份才是正式班表。 |
| POST | `/api/publications/{week_start}` | manager 提交 `source`、`revision`、`expected_version`；**目前正式回 409：發布政策待確認**。下述成功流程為待啟用核心契約。 |
| GET | `/api/publications/{week_start}` | manager 版本清單（新到舊），含收件狀態。 |
| GET | `/api/publications/{week_start}/versions/{version}` | manager 取得特定不可變快照、發布時間／操作者與收件狀態。 |
| GET | `/api/notifications` | 明確連結且啟用的員工，僅查本人系統內通知；不含班表內容。 |
| PUT | `/api/notifications/{notification_id}/read` | 本人明確確認收到通知，不需內容；保留首次 UTC 時間。不是簽署或證明看過班表。 |

`week_start` 沿用報班的明確七日區間，不強制星期一、不猜測下週／業務時區。沒有員工班表版本查閱、撤回、刪版本、重發提醒、外部傳送或自動補發 API。

候選讀取範例：`GET /api/publications/2026-12-07/draft?source=workspace`。未有可行結果、工作區週不符、識別無法對應員工或指派不符既有排班限制時回 409。修改草稿後須重新產生／保存；舊發布快照不隨草稿、員工姓名或聯絡資料變動。舊 `schedules` 沒有班別時段與色彩，回 `types: []`，不拼接其他草稿的資料。

待啟用發布請求格式如下，`revision` 使用 GET 候選取得的實際值，首次 `expected_version=0`：

```json
{"source":"workspace","revision":"候選實際回傳的 64 位十六進位修訂值","expected_version":0}
```

修訂值是內容比對值，不是登入憑證；請求不接受員工清單、通知管道或前端聲稱的檢查通過值。所有寫入沿用登入、CSRF、同來源及每 IP 每分鐘 60 次限制；發布輸入上限 128 KiB。401／403／404／409／413／422／429 與中文 error 均列於 OpenAPI；框架缺少必要 query 的驗證錯誤沿用 FastAPI 格式。

## 已實作的核心與保守限制

- 同一 SQLite `BEGIN IMMEDIATE` 交易內取得候選、檢查修訂與前版號、建立不可變版本及收件紀錄；並行重送不建立重複版本。收件寫入失敗時版本亦回復。
- 版本以指定週連號。`expected_version + revision + source` 識別重送；已成功的舊請求即使草稿已改仍回原版本，不重發。以最新版本重發相同內容也不新增；不同內容需重新取得候選。
- 快照含原保存 payload／result、已知班別及員工編號／姓名，不含員工電話、Email、密碼或聯絡人。檢查班次覆蓋、員工可用時段、每日最多一班、班數上限；不重新求解替換已檢視指派。
- 收件人暫採候選班表 `workers`（含零班者）；發布當下 active 員工且明確連結 active 存在帳號者建立 `recorded` 系統內通知，其餘留 `unavailable` 紀錄。這只是核心提案，不代表簡訊／推播送達。未連結者不建立假帳號，事後連結不補送。
- 查詢通知同時核對原收件帳號與目前員工編號，帳號改連其他員工不能讀前員工通知。未連結回 403，停用帳號沿用 401；跨員工確認紀錄回 404。
- `read_at` 僅是本人按確認收到通知，不自動在 GET 設定，不代表班表已讀、同意或簽署。沒有把通知已讀包裝成設計稿完整「誰已讀班表」。

## 模組邊界與遷移

`publications.py` 擁有版本與收件資料、快照、修訂與重送規則；只讀既有 staff／workspace／schedules，不修改求解器、報班或帳號。`publications_http.py` 處理角色、HTTP 格式、交易及待決政策阻擋，SQLite 同步工作在執行緒內執行。沿用 `availability.own_code` 的明確員工識別，再檢查啟用狀態；不從姓名猜帳號。

`auth.database()` 以既有 `CREATE TABLE IF NOT EXISTS` 方式新增 `publications` 與 `publication_recipients`，週＋版號、版本＋員工各唯一，收件查詢有索引；舊表不搬移、不刪改。`demo.reset()` 同時清除兩張新表，避免示範重置殘留。沒有 PostgreSQL migration 或部署修改。

## 實際驗證

使用既有 SHIFT-S037 Python 3.12 虛擬環境，未安裝套件。工作目錄為 backend。

- `python -m pytest tests/test_publications.py tests/test_api_contract.py -q --tb=short`：23 passed，2 項既有套件棄用警告。包含正式政策未核准時 409 且零寫入的獨立測試。
- 核心成功情境的 clients fixture **只在測試內**替換 `require_publication_policy` 為空操作，隔離待決產品前提後測版本／通知交易；不表示正式 HTTP 已開放，也不替代人工核准。
- 測試涵蓋正常／相同內容重送、八次並行發布單一版本、草稿變動與失效、再次產生後新版、週隔離、原子回復、無解／未知／不完整／缺額／不可用／超班／週外／重複指派、未連結與停用、同名編號、帳號改連／跨員工、確認冪等、未登入／權限、CSRF／來源、128 KiB／限流、重置、OpenAPI 輸入模型／回應欄位及雙向路由。
- `python -m pytest -q --tb=line`：160 passed、2 failed，2 項既有警告。兩項 `test_initialization.py` 因未提供 `DATABASE_URL` 失敗；未執行實際 PostgreSQL Migration／交易驗證，沒有排除或改寫判定。Vue 靜態資產本輪可用，該既有測試通過。
- `node scripts/check-standard.mjs`、`node workspace-packages/engineering-standard/scripts/check.mjs`：通過（0.3.0 引用與格式）；不等於完整架構／靜態分析通過。
- `git diff --check`：通過。

最後調整中文錯誤與識別格式後，執行 `python -m pytest tests/test_publications.py tests/test_api_contract.py tests/test_availability.py tests/test_staff.py tests/test_workspace.py -q --tb=short`：94 passed，2 項既有警告。上述完整回歸為此格式微調前執行；未將最後相關回歸冒稱又一次完整回歸。未執行前端測試、瀏覽器／截圖、外部通知、遠端 CI、部署或人工驗收；本輪無 UI 變動。Ruff／mypy／Import Linter 尚未導入，未執行。

## 待人決定與恢復前提

1. 發布檢查：允許本輪只驗證既有求解限制並揭露缺項，或等七項檢查與資料完備才開放。未獲答案，正式發布保持 409。只有本人確認後，才在後續修改移除政策阻擋並補真實 HTTP 成功驗證。
2. 撤回：永久保留發布且不撤回，或設計撤回狀態與通知。沒有撤回端點。
3. 員工版本可見範圍：只看本人最新版、或看本人歷史版；是否同時限制既有工作區／最新班表端點須另確認。沒有新增員工版內容端點，既有 viewer 能讀草稿的行為未修改。
4. 收件對象與補發：候選班表全員（目前核心提案）或只排到班／指定人員；事後連結要補發或保持不追溯。未提供補發與自選對象 API。
5. 通知管道：維持系統內通知，或另案選定簡訊／Email／推播服務、費用與資料規範。本輪不新增服務，也不傳送外部訊息。

## 全域交接

Portal 已有唯一 SHIFT-S030 工單，未另編號。已唯讀核對 state.json，仍列尚未開始；Portal 共用工作目錄已有大量未提交內容，且超出本任務可寫範圍及獨立分支，不直接修改。全域同步交由派工者在允許的 Portal 工作樹完成：將 SHIFT-S030 標為受阻／部分實作，摘要指向本文件，保留上述測試條件與 2 項環境失敗；執行 `node workspace-management/scripts/progress.mjs` 與 `--check`。本輪未宣稱全域索引已同步或這兩個指令通過。

## 工單留言

```ticket
{"task":"SHIFT-S030","author":"工程","kind":"證據","text":"版本與系統內通知核心及 OpenAPI 已實作；新增功能與契約 23 passed，最後相關回歸 94 passed。成功流程測試隔離待決政策；正式發布仍回 409。完整回歸 160 passed、2 項因缺 DATABASE_URL 失敗。未 commit／push。","evidence":["file:backend/app/publications.py","file:backend/app/publications_http.py","file:backend/tests/test_publications.py","file:backend/contracts/openapi.json","file:docs/ai/SHIFT-S030.md"]}
{"task":"SHIFT-S030","author":"工程","kind":"待人決定","text":"設計稿七項發布檢查缺完整資料與規則，是否准許本輪只驗證既有排班限制？未獲答案，正式發布保持 409。","options":[{"label":"僅驗證既有限制","why":"明示未提供法規等檢查後可另行啟用發布"},{"label":"等完整阻擋檢查","why":"補齊資料與規則後才開放正式發布"}]}
{"task":"SHIFT-S030","author":"工程","kind":"待人決定","text":"發布後能否撤回尚未定案；目前沒有撤回端點。","options":[{"label":"不撤回","why":"保留已通知的不可變發布紀錄"},{"label":"另設撤回流程","why":"需定義員工顯示、通知與稽核規則"}]}
{"task":"SHIFT-S030","author":"工程","kind":"待人決定","text":"員工可查閱哪些發布版本及是否限制既有草稿 API 尚未定案；未新增員工版本內容端點，既有 viewer 讀草稿權限未變。","options":[{"label":"本人最新版","why":"減少舊版誤用，需同步定義草稿授權"},{"label":"本人歷史版","why":"可追溯異動，需定義版本保留與授權"}]}
{"task":"SHIFT-S030","author":"工程","kind":"待人決定","text":"收件人範圍尚待確認；核心暫採班表 workers 全員，未連結或停用者留 unavailable，不事後補發。正式發布未開放。","options":[{"label":"班表全員","why":"零班員工也能知道班表發布"},{"label":"僅有指派者","why":"減少無班員工通知，補發規則另定"}]}
{"task":"SHIFT-S030","author":"工程","kind":"待人決定","text":"本輪僅系統內通知；其他通知管道與未連結員工事後補發仍待本人決定，沒有新增或呼叫外部服務。","options":[{"label":"維持系統內且不補發","why":"無新增服務，保留原收件事實"},{"label":"另案規劃外部管道與補發","why":"先定服務、費用、授權與補發對象"}],"recommend":1}
```

## 派工者驗收（2026-12-21）

162 項通過；工程規範引用一致。未驗證：無畫面；未做真實通知管道。
