# Python 與 FastAPI

用途：在共用原則下保留語言與官方框架慣例。先讀 ../coding-principles.md，再對照專案實際鎖定版本與 ADR。

## 寫法與責任
以功能劃分 router、應用流程、求解規則與持久化；Pydantic 契約與 ORM 模型責任分開。OR-Tools 求解器不得依賴 Request，資料庫 session 邊界明確。避免健康檢查以外的複雜業務直接寫在路由。

## 品質工具與實際狀態
既有 pytest 與 PostgreSQL 整合測試通過。Ruff、mypy、Import Linter 尚未導入；先對實際模組核對 Python 3.12 與套件型別支援，不任意新增大批忽略規則。

每次引入工具記錄實際版本、執行命令、檢查範圍與相容性結果；版本未驗證前只列待辦，不寫入已完成關卡。
