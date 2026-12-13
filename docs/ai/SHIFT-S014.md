# SHIFT-S014：介面改版後重拍截圖與預覽影片

> 狀態：完成，待 Code Review；日期：2026-12-13。
> 分支：feat/SHIFT-S014-screenshots；起點：origin/develop（2936bc6，已含 SHIFT-S012 介面改版與 SHIFT-S013 公開示範模式）。
> 背景：SHIFT-S012 合併後，README 與 Portal 作品頁的截圖、預覽影片仍是改版前畫面（例如「保存班表」按鈕、舊班別色、沒有「列印週班表」）。

## 變更

- `docs/images/schedule.png`：以改版後介面重拍，同檔名、同尺寸 1440×900、淺色主題。畫面為管理者登入後的週班表：摘要 42 人次、覆蓋率 100%、人力不足 0、員工 12，班別圖例與「列印週班表」。
- README 只引用圖片路徑、沒有描述改版前畫面，文字不需修改。
- Portal 用圖（本 Repo 不收錄，另交派工者放入 Portal）：shiftflow-1.jpg（2400×1500）、shiftflow-2.jpg（2304×1256）、shiftflow-3.jpg（2272×1138）、shiftflow-preview.mp4（960×600、H.264、約 7.8 秒）。

## 拍攝方式

- 本機以 `APP_PORT=8118` 啟動（8110 已被其他程序使用，未停止），`SHIFTFLOW_AUTH_DB` 指向暫存區新的 SQLite 檔，未動到 Repo 內的 local-data。
- 以 `python -m app.account_cli --password-stdin` 建立虛構帳號 manager@example.com（manager），密碼隨機產生、未輸出或寫入 Repo。
- 在週班表按「載入示範資料」與「產生班表」，全部為程式內建的虛構員工、班別與需求。
- Playwright（Chromium、colorScheme light、zh-TW）擷取；Portal 圖 deviceScaleFactor 2，-1 為 1200×750 整頁，-2 為 1440 寬的摘要＋團隊週班表區塊裁切，-3 為「需求」頁的每週人力需求卡片。
- 影片以 Playwright recordVideo 錄製實際操作：員工頁 → 點「週班表」→ 按「產生班表」→ 顯示「班表已產生並自動儲存。」；ffmpeg 轉為 H.264 yuv420p、無音軌、faststart、移除中繼資料。

## 驗證（2026-12-13 實際執行）

- 逐張檢視輸出圖片與影片截圖：淺色主題、無錯誤訊息、只有虛構資料；側欄底部帳號區不在任何畫面內。
- 拍攝期間瀏覽器唯一的錯誤回應為 `GET /api/demo` 404，屬未開啟示範模式時的預期行為。
- `node scripts/check-standard.mjs`、`git diff --check`、gitleaks（commit 範圍）結果見 PR。

## 未完成與交接

- Portal 素材替換需在 Portal Repo 另開任務處理；本任務不修改 Portal。
- 深色主題與手機寬度截圖未重拍。
