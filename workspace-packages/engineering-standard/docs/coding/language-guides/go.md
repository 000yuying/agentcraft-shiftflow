# Go 與官方 Laravel Go

用途：在共用原則下保留語言與官方框架慣例。先讀 ../coding-principles.md，再對照專案實際鎖定版本與 ADR。

## 寫法與責任
package 依業務責任命名；context.Context 傳遞取消與 timeout。交易與錯誤明確回傳；由需要者定義小型介面，避免複製 PHP 的抽象層。使用模組附帶官方文件與 Skills，不套用 Goravel／GoFrame API。

## 品質工具與實際狀態
既有 go test 與 build 有證據；gofmt、go vet、go test -race 可作逐步關卡。golangci-lint／depguard 尚未導入，需核對 Go 1.27 相容性與規則成本。

每次引入工具記錄實際版本、執行命令、檢查範圍與相容性結果；版本未驗證前只列待辦，不寫入已完成關卡。
