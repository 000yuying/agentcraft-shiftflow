# 正式技術方向與歷史保留

目的：讓所有 Agent 使用同一份最新人工選型，避免把已成功的試作誤認為正式產品決策。版本以產品實際鎖檔與 ADR 為準，不在每次建置自動升級。

| 專案 | 最新人工指定 | 驗證原則 |
| --- | --- | --- |
| Office | Laravel PHP、相容 Filament、SQLite；本機優先 | 保留既有程式，漸進擴充分層與模組邊界。 |
| FlowERP | 官方 Laravel Go、Vue 3／TypeScript、PostgreSQL | Beta 可用，不替換 Goravel、GoFrame、Gin。 |
| PocketPOS | 官方 Laravel Rust、Tauri 2／Vue 3／TypeScript、本機 SQLite；遠端 PostgreSQL 依需求 | 本機離線交易不依賴遠端 API；Rust 框架負責需要遠端的 API／同步管理。 |
| ShiftFlow | FastAPI、Pydantic、SQLAlchemy、Alembic、OR-Tools、PostgreSQL、Vue 3／TypeScript | 求解規則獨立；uv 與鎖檔須實測後導入。 |
| MiniMarket | Kotlin Spring Boot 後端、PostgreSQL；Compose Android、Room | Ktor 僅保留技術試作，透過 ADR 接續 Spring Boot；不導入 KMP／Compose Multiplatform。 |
| Portal | 保留現有靜態介面、建置與 Mermaid | 不為配合其他專案重寫；TypeScript 採漸進評估，不宣稱現有 JavaScript 已全部轉換。 |
| Infrastructure | Terraform、Docker Compose、GitHub Actions；Cloudflare、GCP 優先／AWS 替代 | 觀測工具依需求導入，部署及付費仍須明確授權。 |
| Engineering Standard | Markdown／YAML、GitHub Actions、品質工具 | 規範版本化，使用各語言慣例與真實執行證據。 |

升級 Laravel Go／Rust 另登記獨立任務並驗證回歸，不因 Beta 自行替換框架。Rust 使用 Cargo.lock／rust-toolchain.toml，Python 以實際驗證後的 pyproject.toml／uv.lock 管理，Kotlin 使用 Wrapper、Version Catalog 與依賴鎖；未建立前明確標為待辦。
