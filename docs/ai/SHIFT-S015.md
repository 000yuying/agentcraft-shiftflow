# SHIFT-S015：ShiftFlow 排班系統前端改版（高保真畫板落地）

> 狀態：規格完成，實作中；日期：2026-12-13。
> 分支：feat/SHIFT-S015-frontend-redesign；起點：origin/develop（6ad9afa）。
> 依據：本人已核准的高保真畫板，收錄於 docs/design/hifi/；規格見 [SHIFT-S015-frontend-redesign.md](../design/SHIFT-S015-frontend-redesign.md)。

## 目標

- 週班表改為「一眼看出缺人、直接找人補班」：缺人警示列、每日覆蓋率分段條、「未排班次」列、可補人選抽屜（排入後覆蓋率即時更新）。
- 配色改為冷調藍白（淺色預設，品牌 #2E3A8C）與炭灰深色（品牌 #9DA8F0），取代 brand.md 原 #2541D6／#8EA2FF；導入定案 Logo（三條錯開橫條）。
- 員工比對與指派一律使用求解契約的員工識別，畫面支援同名標籤與「編號 · 職別 · 時數」。

## 範圍外與需人工決定

- 員工編號、同名並存、職別、人工補人結果保存都需要修改後端契約（`Workspace.workers[]` 目前只有 name／max／types／days，且以姓名為唯一識別），本任務不改 API，細節見規格「這次不做」。
- 本次補人為頁面內「暫排」，不寫回伺服器。

## 驗收條件

見規格第 13 節。

## 進度

- [x] 建立 worktree 與分支，收錄畫板檔至 docs/design/hifi/。
- [x] 撰寫規格與對比度實算（python3）。
- [ ] 前端實作與測試。
- [ ] 提交、推送與開 PR。
