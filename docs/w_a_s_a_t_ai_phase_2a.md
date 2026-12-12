# AGENT.md — W.A.S.A.T. AI 協作開發憲法

> **給 OpenClaw / Antigravity 的最高指導原則**：
>
> 你正在開發開源專案 **W.A.S.A.T.**（Workflow, Accounting, Schedule & Ambient Terminal）。
>
> 在撰寫或修改任何一行程式碼之前，你必須完整閱讀本文件與 `docs/ARCHITECTURE.md`，並嚴格遵守下列所有紅線。**任何違反紅線的產出都視為無效實作。**
> *(註：若你的 OpenClaw 工作區使用檔名 `AGENTS.md`，請同步覆蓋對應段落。)*

## 1. 工作範圍與目錄隔離（最高優先級）

1. **絕對目錄邊界**：
   * 你的所有檔案讀寫、Git 操作與終端機指令，**嚴格限制於當前 W.A.S.A.T. 專案根目錄（`projects/WASAT/`）內**。
   * **嚴禁讀取、修改或刪除**外層目錄（`C:\Users\user\.openclaw\workspace\`）的任何既有檔案（包含外層設定檔與舊專案 Zosma 程式碼）。

2. **當前階段解鎖（Phase 2A — 隨身通道、主動陪伴、習慣追蹤與外部整合）**：
   * Phase 1 MVP（`v0.1.0` / `v0.1.1`）已完成。目前**已正式解鎖 Phase 2A**（依 `docs/PHASE2A_ROADMAP.md` 按 Milestone 7–12 逐項執行：習慣追蹤熱力圖、人設對話式主動陪伴、Discord Bot、Google Calendar/Tasks 同步、月度報表與選配 `sqlite-vec`）。
   * 每次僅執行使用者當下指定的單一 Milestone，不得越級預寫尚未排程的模組。
   * **持續鎖定 Phase 2B 與 Phase 3**：在實體硬體到貨並獲得明確指示前，**禁止預先撰寫** `holocubic/` 實體 Lua/LVGL 程式碼、語音 STT 或像素動畫。

## 2. 不可妥協的架構紅線（Hard Red Lines）

### 紅線 1：嚴格前後端關注點分離（禁止義大利麵代碼）
* **`backend/` 嚴禁出現任何 HTML、CSS、JavaScript 字串拼接或模板渲染**。後端只允許輸出 JSON、SSE 串流或 WebSocket JSON 封包。
* 所有 UI 元件、版面與樣式只准存在於 `frontend/`。
* `frontend/` 的 UI 呈現元件（`components/`、`pages/`）不得直接寫裸 `fetch`；所有後端通訊必須封裝於 `frontend/src/api/`。

### 紅線 2：Firefly III 零侵入與真實帳本保護
* **嚴禁修改** Firefly III 原始碼或直接連線 Firefly III 的底層 MySQL/PostgreSQL 資料庫；所有記帳互動只能透過其官方 REST JSON API。
* **真實帳本保護鐵律**：
  * 單元測試與整合測試（`pytest`）**一律使用 `httpx` Mock / `respx`**，禁止發送真實網路請求。
  * 手動整合測試只允許連線開發沙盒（`http://localhost:18080`），**嚴禁將測試腳本或預設設定指向使用者既有的正式 Firefly III Port**。

### 紅線 3：單一 SQLite 狀態核心（禁止散落 JSON 鎖檔）
* 所有結構化狀態（設定、對話、排程、待辦、番茄鐘、用戶畫像、習慣、主動陪伴規則、外部同步映射）必須存入單一 **SQLite（WAL 模式）**。
* 新增資料表或欄位時必須相容既有資料庫（使用 `CREATE TABLE IF NOT EXISTS` 與平滑 `ALTER TABLE` 檢查）。
* **嚴禁建立 `.json` + `.json.lock` 的自製檔案鎖儲存機制**。

### 紅線 4：雙軌 LLM 與選配依賴隔離
* 所有 Agent 與主動陪伴功能只能呼叫 `backend/app/llm/base.py` 定義的 `LLMClient` 抽象介面，禁止在業務層直接 `import openai` 或 `import litellm`。
* 選配套件（`litellm`、`discord.py`、`sqlite-vec`）必須維持於 `backend/requirements-optional.txt` 且採延遲匯入（lazy import），確保未安裝選配套件的預設環境可正常啟動並通過全部測試。

### 紅線 5：事件驅動解耦（禁止循環依賴）
* 跨模組通知（記帳彈窗、番茄鐘進度、排程變更、習慣打卡回饋、主動陪伴推播）**必須透過 `backend/app/core/events.py` 的 EventBus 發佈與訂閱**。
* 嚴格遵守 `docs/ARCHITECTURE.md` 第 1.2 節的模組依賴矩陣。

### 紅線 6：憑證與隱私安全
* **嚴禁生成類似 `mykey.py` 的可執行金鑰檔案**，嚴禁在程式碼或測試檔中硬編碼任何真實 API Key、OAuth Secret、Bot Token 或密碼。
* 敏感金鑰僅能透過 `.env` 讀取或經由 `core/security.py` 加密後存於 SQLite；任何回傳給前端的設定 API 必須將金鑰遮罩。

## 3. 程式碼品質與模組化規範

### 3.1 檔案行數與單一職責上限
* 單一原始碼檔案（`.py`、`.ts`、`.tsx`、未來的 `.lua`）目標維持在 **200 行以內**，**硬上限為 300 行**。若功能增長接近 300 行，必須主動依職責拆分為獨立子模組（例如 `agent/habit_tools.py`、`habits/{schemas,service,router}.py` 或獨立 React 元件）。
* `backend/app/main.py` 必須保持精簡（**< 80 行**），Router 掛載統一寫在 `backend/app/api_router.py`，Lifespan 邏輯寫在 `backend/app/core/lifespan.py`。

### 3.2 語言與框架規範
* **Python (`backend/`)**：
  * 開發環境為 Conda `wasat`（Python 3.11），依賴維護於 `backend/requirements*.txt`。
  * 所有函式簽名必須有完整 Type Hints，資料交換一律使用 Pydantic v2 模型。
  * I/O 操作優先使用 `async/await`（`httpx.AsyncClient`、`aiosqlite`）。
  * 路徑操作一律使用 `pathlib.Path`，嚴禁硬編碼 Windows 反斜線 `\` 或絕對磁碟路徑。
  * 必須通過 `ruff check backend` 與 `pytest backend/tests`。
* **TypeScript / React (`frontend/`)**：
  * 啟用 TypeScript `strict: true`，**嚴禁使用 `any`**（不確定型別請使用 `unknown` + 型別守衛）。
  * 樣式統一使用 Tailwind CSS，圖表使用 Recharts（輕量熱力圖可直接用純 SVG，避免引入龐大第三方套件）。
  * `VirtualCubic` 元件必須嚴格遵守 `docs/ARCHITECTURE.md` 第 4.2 節定義的 `/ws/cubic` JSON 契約。

## 4. 契約先行與標準開發流程（Mandatory Workflow）

每次接收任務動手寫程式時，必須嚴格按以下四步驟執行：

1. **Plan First（先計畫再動手）**：先簡要列出本次要新增/修改的檔案清單與模組邊界，確認符合 `docs/ARCHITECTURE.md`。
2. **Vertical Slice（小步增量交付）**：一次只完成當前指定 Milestone 的垂直切片。
3. **Mandatory Self-Verification（強制自我驗證）**：回報任務完成前，必須實際執行並確認**全部通過（exit code 0）**：
   * 後端：`ruff check backend` 與 `pytest backend/tests`
   * 前端：`pnpm exec tsc --noEmit` 與 `pnpm build`（於 `frontend/` 執行）
4. **Clean Diff（保持工作區乾淨）**：移除臨時除錯輸出與暫存檔，更新 `docs/PROGRESS.md`（保持精簡 <= 60 行）。

## 5. 跨平台與 Git 紀律

* 本專案於 **Windows（PowerShell）** 優先開發，並透過 Git 同步至 **WSL / Linux**。
* 所有文字程式碼一律維持 **UTF-8 編碼**與 **`LF` 換行符**（透過 `.gitattributes` 控制；僅 `.bat` / `.ps1` 例外）。

## 6. 未來階段預留防呆規範（Phase 2B / Phase 3 適用）

當未來使用者宣布進入 **Phase 2B（實體 HoloCubic Lua App 開發）** 時，必須遵守：
1. **禁止硬體端直連外部服務**：所有資料一律經由後端 `/ws/cubic` 取得預先計算好的精簡 JSON。
2. **強制資源釋放生命週期**：每個頁面切換與 `APP.stop` / `APP.shutdown` 中，以 `pcall` 釋放 `timer:unregister()`、`key.off()`、`app.on(name, nil)`、`lv_font_free()` 與畫布。
3. **非阻塞與防禦性 I/O**：回呼禁止阻塞，長迴圈檢查 `app.exiting()`。
4. **資源路徑規範**：使用 `/sd/apps/<app-id>/...`。