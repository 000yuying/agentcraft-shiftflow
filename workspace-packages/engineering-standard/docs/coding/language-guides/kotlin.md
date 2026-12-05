# Kotlin、Spring Boot 與 Compose

用途：在共用原則下保留語言與官方框架慣例。先讀 ../coding-principles.md，再對照專案實際鎖定版本與 ADR。

## 寫法與責任
最新正式後端為 Spring Boot，以 Controller 協調使用情境；保留 Ktor 作技術試作歷史。行動端採適量 MVVM，以不可變 UI state 與明確事件處理狀態。資料來源管理網路及本機儲存，核心規則不依賴 Composable；coroutine 支援取消並設定外部 timeout。

## 品質工具與實際狀態
Ktor 試作的 Gradle 測試與 JAR 有證據，不等於 Spring Boot 已驗證；Spring Boot、JPA／Flyway、Spring Security 與 Testcontainers 須接續相容性試作。ktlint、detekt、Konsist／架構測試與 Android UI 測試尚未導入；先確認 Kotlin 2.4.20、Gradle 9.5.1 、Spring Boot 與 Android plugin 相容性，不以 JVM 測試替代 Android 驗收。

每次引入工具記錄實際版本、執行命令、檢查範圍與相容性結果；版本未驗證前只列待辦，不寫入已完成關卡。

Android 第一階段僅 Jetpack Compose，不導入 KMP／Compose Multiplatform。正式價格、折扣、庫存及訂單驗證由後端負責，不信任 App 傳入的計算結果。
