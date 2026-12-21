# SHIFT-S069：develop 自動部署到示範站

- 日期：2026-12-15
- 分支：`feat/SHIFT-S069-auto-deploy-dev`
- 狀態：待 Code Review。2026-12-21 主機已接入，手動部署 dev（run 50651467877）成功，原暫緩條件解除。

## 背景

Infrastructure 最初規劃（INFRA-S006）為「develop 自動部署到測試、main 手動部署到正式」，後續 CI/CD 實作（INFRA-S008、S009）改為全部手動觸發。本人 2026-12-15 決定回到最初規劃。

## 變更

- `.github/workflows/release.yml`
  - deploy 工作條件改為：推送到 develop，或手動觸發且目標不是 none。
  - 新增工作層級變數 `TARGET`：推送時固定為 `dev`，手動觸發時取選擇的目標；原本讀 `inputs.target` 的步驟改讀 `env.TARGET`。
  - 保留「dev 只能從 develop、prod 只能從 main」檢查；推送到 main 不會部署。
  - 檔頭說明改為新規則。
- `README.md`：部署說明改為 develop 自動部署、prod 手動觸發。

## 驗證

- 以 YAML 解析確認 workflow 語法與 deploy 條件；本機無 actionlint。
- 實際自動部署需合併到 develop 後於 Actions 確認 deploy 印出「部署完成：<產品> <SHA>」。

## 相關

- Infrastructure INFRA-S016：同步更新 CI/CD 指南與 README。
