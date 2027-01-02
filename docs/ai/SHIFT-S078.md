# SHIFT-S078：修正示範站字型並更新 README

日期：2027-01-01。狀態：待 Code Review 與本人驗收。

## 問題

- 示範站的 `/fonts/inter-latin-wght-normal.woff2` 回 500，畫面退回系統字型。原因是 `Dockerfile` 只複製 HTML、JS、CSS，沒有複製 `frontend/fonts`；本機直接讀原始碼，所以測試沒發現。
- README 仍寫「沒有放上網路」「發布尚未串接畫面」，與現況不符。

## 調整

- `Dockerfile` 複製 `frontend/fonts`，並新增測試檢查這一行。
- README 更新部署狀態、選單、發布流程與未完成項目。

## 限制

- 示範站要等合併並重新部署後才會修好。
- 請假、打卡、工時報表與多店總覽只有後端，畫面不在本次範圍。
