# 分層與依賴方向

讓修改畫面、商業規則或儲存方式時，不必同時改動全部程式。

## 責任分工
表示層（Controller／Router／Handler）接收輸入、呼叫使用情境、產生回應；不承擔複雜交易規則。Application Service 協調權限、交易與外部操作；核心規則在有實際複雜度時獨立，不能依賴 HTTP、ORM 或 Agent CLI。

一般依賴方向為表示層 → 應用流程 → 核心規則。資料庫與外部介面依框架慣例管理；需要核心隔離時由應用層協調 Adapter，不由核心呼叫外部具體類別。簡單 CRUD 可直接使用 ORM，不強制空殼 Repository。

Reference Implementation：Office 的 DependencyRules 只處理依賴圖及完成狀態；TaskManager 在資料庫交易內讀取快照並呼叫規則。框架相關驗證例外仍由 TaskManager 轉換，不進入核心。

PHP token 檢查可驗證宣告的命名空間依賴及循環；其他語言尚未導入同等規則時，必須標示未執行。
