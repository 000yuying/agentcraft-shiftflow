# 本機登入後的排班請求

契約見 backend/contracts/openapi.json。既有 scheduling 請求現在需有效工作階段。
先透過登入 API 使用自行建立的測試帳號取得 Cookie，再呼叫 /api/auth/me 取得 csrf。
執行 collection 時以本機秘密變數提供 sessionToken、csrfToken 與 baseUrl；不要將真實值存入版本控制。
未登入預期 401；檢視者對求解／保存預期 403；完整帳號生命週期案例由 backend/tests/test_auth.py 使用隔離 SQLite 執行。


第六輪新增工作區 GET／PUT 請求。`workspace-save.request.yaml` 會取代工作區並產生一份合成班表，僅在獨立測試服務以 manager 工作階段執行；GET 可使用 manager 或 viewer 工作階段。草稿 PUT 不需可行，`generate: true` 才求解並保存結果；修改草稿會清除過期結果。共用工作區沒有版本衝突合併，最後完成寫入者為準。

本地結構檢查：`postman collection lint postman/collections/scheduling`。此檢查不會呼叫 API；真實隔離 SQLite 的授權、讀回與升級證據見 `backend/tests/test_workspace.py`，不把 lint 當作實際請求通過。

SHIFT-S006：baseUrl 請使用 `(cd backend && python -m app.local_config)` 的輸出，與 APP_PORT 一致；不保存另一份預設埠號。寫入 Origin 若有提供，必須是設定埠號的 loopback 並與請求來源相同。
