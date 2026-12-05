# PHP 與 Laravel

用途：在共用原則下保留語言與官方框架慣例。先讀 ../coding-principles.md，再對照專案實際鎖定版本與 ADR。

## 寫法與責任
依 Laravel 官方慣例使用 Request、Controller、ORM 與容器，複雜規則才抽離。採 PHPUnit 的純規則測試及 feature 測試；不強制為 Eloquent 建立 Repository。

## 品質工具與實際狀態
Office 已使用 Pint、PHPUnit 與原生 PHP token 邊界檢查。Larastan 3.16.0／PHPStan 2.4.0 已依官方相容性安裝鎖定，Office 的 app 範圍 Level 5 檢查通過；明確解析 casts()，使用正確關聯泛型，不以 baseline／ignore 隱藏問題。Deptrac、Pest Arch 尚未安裝，不宣稱已執行。官方相容性來源：https://packagist.org/packages/larastan/larastan。

每次引入工具記錄實際版本、執行命令、檢查範圍與相容性結果；版本未驗證前只列待辦，不寫入已完成關卡。
