# 本機登入後的排班請求

契約見 backend/contracts/openapi.json。既有 scheduling 請求現在需有效工作階段。
先透過登入 API 使用自行建立的測試帳號取得 Cookie，再呼叫 /api/auth/me 取得 csrf。
執行 collection 時以本機秘密變數提供 sessionToken、csrfToken 與 baseUrl；不要將真實值存入版本控制。
未登入預期 401；檢視者對求解／保存預期 403；完整帳號生命週期案例由 backend/tests/test_auth.py 使用隔離 SQLite 執行。
