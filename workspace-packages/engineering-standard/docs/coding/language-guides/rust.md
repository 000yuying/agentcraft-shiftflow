# Rust 與官方 Laravel Rust

用途：在共用原則下保留語言與官方框架慣例。先讀 ../coding-principles.md，再對照專案實際鎖定版本與 ADR。

## 寫法與責任
優先明確型別、Result、ownership 與組合；依真實替換需求定義 trait，不為每個 struct 建立 trait。核心規則避免依賴 Axum／ORM；遵守官方框架 module 與測試慣例。

## 品質工具與實際狀態
既有 cargo test 通過。rustfmt、Clippy 與模組依賴檢查須先確認工具鏈 component；尚未執行者不得宣稱通過。Tauri 前端 build 不等於桌面安裝檔驗收。

每次引入工具記錄實際版本、執行命令、檢查範圍與相容性結果；版本未驗證前只列待辦，不寫入已完成關卡。
