# TypeScript 與 Web 前端

用途：在共用原則下保留語言與官方框架慣例。先讀 ../coding-principles.md，再對照專案實際鎖定版本與 ADR。

## 寫法與責任
型別清楚、依功能組織畫面與狀態；資料契約、UI 與外部呼叫分開。避免 any、巨型元件與隱性共享狀態。小型靜態 Portal 保留既有架構，不因統一而改寫框架。

## 品質工具與實際狀態
Tauri Vue 型別檢查及 build 已通過，Portal／Office 有 Playwright。ESLint、dependency-cruiser、Vitest 尚未全面導入；依 Vite／Vue／TypeScript 鎖定版本確認相容性，避免重複既有工具。

每次引入工具記錄實際版本、執行命令、檢查範圍與相容性結果；版本未驗證前只列待辦，不寫入已完成關卡。
