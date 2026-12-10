# W.A.S.A.T. 專案報告架構書（Project Blueprint）

> **W.A.S.A.T.** — **W**orkflow, **A**ccounting, **S**chedule & **A**mbient **T**erminal  
> 一套開源、自託管、模組化的個人生活智能體平台：結合專業複式記帳、日常排程與記憶管理、統一網頁中控台，並可選配實體桌面終端（HoloCubic）與隨身通訊機器人（Discord）。

- **文件用途**：確認專案願景、系統邊界、開源取捨策略、MVP 範圍與演進路線，作為後續撰寫 `ARCHITECTURE.md`（系統架構設計）與 `AGENT.md`（AI 協作開發憲法）的基準文件。
- **文件狀態**：Draft v1.2（完整恢復 v1.0 細節，並整合「HoloCubic 延至 Phase 2＋Phase 1 虛擬模擬器先行」、「既有 Firefly 雙軌保護」與「Windows/Git 隔離策略」）
- **協作開發工具**：OpenClaw / Antigravity

---

## 1. 專案願景與核心設計原則

### 1.1 產品定位
W.A.S.A.T. 不只是單純的記帳工具或聊天機器人，而是一個**以個人 Agent 為核心中樞的生活操作系統**：
- **無硬體門檻（Open-Source First）**：沒有 HoloCubic 的一般使用者，只需透過 Docker 啟動即可完整使用「統一 Web 控制中心 + 智能記帳 + 排程與時間線」，並可在網頁上體驗內建的虛擬終端卡片。
- **硬體無縫加值（Ambient Terminal）**：連接實體 HoloCubic 後，系統升級為具象化的桌面環境終端——平常是陪伴型待機桌寵，在記帳、倒數計時或提醒觸發時，自動切換為資訊看板與互動氣泡。

### 1.2 核心工程原則
1. **高度模組化與低耦合**：記帳、Agent、排程、前端介面、硬體閘道各自獨立，避免單體義大利麵程式碼。
2. **嚴格關注點分離**：後端嚴禁內嵌 HTML/CSS；硬體端不處理複雜商業邏輯；外部開源核心（Firefly III）零侵入。
3. **契約先行與軟硬解耦（Protocol-First）**：先定義並驗證後端 WebSocket JSON 狀態協議，搭配網頁端虛擬終端模擬器完成全流程除錯，待實體硬體到貨後即可無痛對接。
4. **新手友善與進階可擴充並存**：預設開箱即用（單一 SQLite、OpenAI 相容 API、既有或一鍵部署 Firefly），進階功能（LiteLLM、語意向量檢索、Discord Bot、HoloCubic 進階互動）全部以選配模組或外掛形式掛載。
5. **AI 協作可維護性**：架構與目錄邊界清晰，確保未來交由 OpenClaw / Antigravity 持續開發與迭代時不會改 A 壞 B。

---

## 2. 三大開源參考專案的取捨與整合策略

考量三個專案橫跨不同語言（PHP、Python、Lua）且程式碼品質落差極大，本專案採取 **「黑盒服務 + 核心重寫 + 原生開發」** 策略，**不直接拼貼原始碼**：

| 來源專案 | 原始技術與現況 | W.A.S.A.T. 處理策略 | 保留 / 借鏡的精華 | 果斷捨棄的部分 |
| :--- | :--- | :--- | :--- | :--- |
| **Firefly III** | PHP 成熟專案、架構穩定 | **黑盒服務（零侵入）**<br>支援直連既有容器或透過 Docker Profile 一鍵啟動 | 複式記帳核心、標籤/分類/預算引擎、完整 REST JSON API | 不修改其 PHP/Blade 原始碼，不自行重造帳本底層 |
| **Aggie (G4W)** | Python 混雜 JS/HTML/CSS 與大量膠水腳本 | **只讀不搬（汲取設計後重寫）**<br>改用 FastAPI + SQLite 乾淨重構 | `agent_loop.py` 與 `reflect/` 的反思與記憶壓縮思路、`memory/` 帶時間戳的用戶畫像、`sche_tasks/` 對話轉排程 Prompt、人設 Markdown 分節注入、日/週/月時間線與統計視覺概念 | `desktop/` (`G4W.exe`/`pywebview`)、`tools/` Windows/WSL 腳本、`G4W-data/` 易出 Bug 的 `.json.lock` 鎖檔架構、`G4W-embedding/` 過重的 4–8 GB 本地 PyTorch、`simphtml.py`、`mykey.py`、微信 iLink 通道 |
| **HoloCubic Apps** | Lua + LVGL，跑於設備 SD 卡 | **參考官方規範從零開發專屬 App**（實體開發排入 Phase 2B） | `package/` 部署結構（`app.info` + `main.lua`）、`weather` 網路/JSON 寫法、`2048` 按鍵與資源釋放規範、固件原生檔案上傳 API (`/api/system/fs/upload`)、`service_ui` 背景浮層畫布、`Spectrum` 音訊 FFT（後期） | 商店無關範例 App；初期不碰複雜 C/C++ Host ABI 擴充 |

---

## 3. 系統總架構與技術選型

### 3.1 系統分層架構圖

```text
+-----------------------------------------------------------------------------+
|                           使用者互動入口層 (Clients)                          |
+---------------------------+-----------------------+-------------------------+
|  [Phase 1 - MVP]          |  [Phase 2A]           |  [Phase 2B -> Phase 3]  |
|  Unified Web Dashboard    |  Discord Bot          |  HoloCubic (68x46 mm)   |
|  (Vite + React + Tailwind)|  (Slash Cmd / Push)   |  (Lua + LVGL + WS/I2S)  |
|  + Virtual Cubic 模擬器    |                       |  (硬體到貨後直連同協議)  |
+-------------+-------------+-----------+-----------+------------+------------+
              | HTTP / WS               | Bot API                | LAN WebSocket (主動連入)
==============v=========================v========================v=============
                      Docker Compose 統一運行環境 (Backend Host)
+-----------------------------------------------------------------------------+
|                     W.A.S.A.T. Core Backend (Python + FastAPI)              |
|  +------------------+  +------------------+  +---------------------------+  |
|  |   Agent Engine   |  | Scheduler Engine |  |   Cubic Gateway (WS Hub)  |  |
|  | - Dual LLM Layer |  | - APScheduler    |  | - State Machine Push      |  |
|  | - Tool Calling   |  | - Daily/Monthly  |  | - Event Pop-up Triggers   |  |
|  | - Persona (MD)   |  |   Cron & Review  |  | - Virtual/Real 雙端共用   |  |
|  |                  |  |                  |  | - (P3) Audio STT Stream   |  |
|  +--------+---------+  +--------+---------+  +-------------+-------------+  |
|           |                     |                          |                |
|  +--------v---------------------v--------------------------v-------------+  |
|  |  Finance Adapter  |  Memory & Data Layer (SQLite) |  Channel Adapters |  |
|  |  (Firefly Client) |  - Structured Tables          |  - Web / Discord  |  |
|  |                   |  - FTS5 Full-Text (Default)   |                   |  |
|  |                   |  - sqlite-vec (Optional)      |                   |  |
|  +--------+----------+-------------------------------+-------------------+  |
+-----------|-----------------------------------------------------------------+
            | REST JSON API + PAT (支援「開發沙盒 18080」與「既有真實 Firefly」雙軌切換)
            v
+-----------------------------------------------------------------------------+
|        Firefly III Container + DB (黑盒服務 / 支援 --profile with-firefly)   |
+-----------------------------------------------------------------------------+
```

### 3.2 各層核心技術選型決策

#### 1. 部署底座與開發隔離：`docker compose` + 雙軌 Firefly 策略
- **開發隔離（Windows 優先衝刺）**：專案獨立建置於 `C:\Users\user\.openclaw\workspace\projects\WASAT\` 獨立 Git 倉庫，不碰外層 Zosma 與 OpenClaw 系統檔，並透過 `.gitattributes` 強制 `LF` 換行符，確保後續透過 `git push / pull` 同步至 WSL / Linux 零異常。
- **既有 Firefly III 資料零風險保護**：
  - **開發測試期**：透過 `infra/docker-compose.dev.yml` 啟動完全獨立的 Firefly III 開發沙盒（Port `18080`、獨立資料卷），避免 AI 測試時汙染真實帳本。
  - **正式自用與開源發佈**：正式 `docker-compose.yml` 採用 Docker Compose `profiles` 設計——已有 Firefly III 的老手可直接透過 `.env` 填入既有網址（容器內用 `host.docker.internal`）無痛銜接；從零開始的新手執行 `docker compose --profile with-firefly up -d` 即可一鍵啟動完整套組。
- **Docker 與 HoloCubic 串接機制**：
  - 採用 **「終端主動連向後端」的反向 WebSocket 長連線**（`ws://<宿主機區網IP>:8000/ws/cubic`），完全相容 Windows (Docker Desktop)、macOS 與 Linux Docker 環境，無須處理複雜的容器網橋探索問題。
  - 未來部署 Lua 程式碼到小電視時，透過固件原生 `PUT /api/system/fs/upload`（填入設備區網 IP）即可一鍵更新。

#### 2. 後端核心：Python + FastAPI
- **嚴格純 API 輸出**：僅提供 REST JSON 與 WebSocket 端點，禁止輸出或拼接任何前端 HTML/CSS。
- **雙軌 LLM 抽象層（`LLMClient` Interface）**：共用同一套 Agent 與 Tool Calling 邏輯，底層可無縫切換：
  - **路徑 A（預設 / 新手友善）**：使用官方 `openai` Python SDK，支援所有 OpenAI 相容端點（OpenAI、DeepSeek、Gemini 相容 API、Ollama、各式 API 中轉站），只需填寫 `Base URL`、`API Key`、`Model Name` 即可運作。
  - **路徑 B（選配 / 進階玩家）**：將 `LiteLLM` 設為 optional dependency，開啟後支援原生 Claude、AWS Bedrock、多模型自動容錯（Fallback）與精細 Token 成本統計。
- **安全憑證管理**：棄用 `.py` 寫死金鑰的做法，全面採用 `.env` 與 Web UI 加密儲存設定。

#### 3. 資料庫、排程與記憶檢索：SQLite 單一核心 + 分層混合檢索
- **根治排程 Bug**：使用單一 **SQLite** 資料庫搭配 **APScheduler**，以交易級寫入取代 Aggie 散落的 `.json.lock` 鎖檔，確保排程、待辦、提醒與時間線紀錄穩定不漏觸發。
- **記憶檢索兩層架構**：
  - **第一層（預設必裝，零依賴）**：**SQLite FTS5** 全文檢索 + 結構化長期記憶（持續更新並保留歷史時間戳的用戶畫像 + 每日/每週壓縮摘要）。
  - **第二層（進階選配，Plugin）**：**`sqlite-vec`** 輕量向量擴充（同一個 SQLite 檔案內運作，不另開向量容器）搭配外部 Embedding API（OpenAI / Gemini / Ollama），滿足日常閒聊與模糊記憶的語意回溯。

#### 4. 統一前端介面：Vite + React + Tailwind CSS（含 Virtual Cubic 模擬器）
- **為何選 Vite 而非 Next.js**：自託管專案已有 Python FastAPI 後端，純 SPA 打包後體積小、免養 Node.js SSR 容器、無 Server/Client Hydration 陷阱，對開源維護與 AI 協作最友善。
- **介面整合體驗**：搭配 `shadcn/ui` 與 `Recharts`，在同一套視覺風格中整合「Agent 對話」、「記帳快覽與快速記帳」、「日/週/月時間線與圓餅/趨勢圖表」、「人設與模型設定」、「終端連線狀態監控」。需要進階複式帳務核對時提供一鍵開啟 Firefly III 原生介面。
- **內建 Virtual HoloCubic 模擬器（Phase 1 關鍵解法）**：在前端實作一個等比例（68×46 mm）的「虛擬終端預覽視窗」，透過與實體硬體**完全相同的 `/ws/cubic` WebSocket 協議**連線，並附帶模擬實體按鍵（`LEFT / RIGHT / UP / DOWN / HOME`）。不僅讓你在硬體到貨前就能 100% 視覺化驗證所有推播狀態，也讓沒有硬體的開源用戶能直接在桌面上體驗相同互動。

#### 5. 實體終端：HoloCubic（68 x 46 mm，純 Lua + LVGL）
- **狀態機驅動顯示（Event-Driven Ambient Display）**：
  - **待機狀態**：顯示時間與對應待機畫面（未來擴充隨機表情、睡覺、發呆、聽音樂跳舞）。
  - **事件觸發彈出**：僅在特定事件發生時主動切出資訊卡片（例如：剛記完帳彈出「今日花費、剩餘預算、分類圓餅圖」；開啟番茄鐘顯示「倒數進度條」；有提醒時顯示 Agent 訊息），一段時間後或按鍵確認後自動回到待機狀態，同時保留實體按鍵手動切換能力。

---

## 4. 階段性功能規劃與演進路線（Roadmap）

### Phase 1：MVP 純軟體核心閉環（5 天衝刺目標，不依賴實體硬體）
> **目標**：在硬體到貨前，把所有可實機測試的純軟體核心、契約與 UI 一次跑通——「Web UI <-> Agent 核心 <-> Firefly III 沙盒/既有帳本 & 排程 <-> Cubic Gateway & 網頁虛擬模擬器」。

1. **基礎設施與設定**
   - 建立 Monorepo 結構、`infra/docker-compose.dev.yml`（Firefly `18080` 測試沙盒）、正式 `infra/docker-compose.yml`（支援 `--profile with-firefly`）與 `.env.example`。
   - Web 首次設定引導（填入 Firefly URL/PAT 與 LLM API 設定，提供連線測試按鈕）。
2. **Firefly III 記帳整合模組（`finance`）**
   - 封裝 Firefly III REST API：新增收支交易、查詢今日花費、查詢本月預算與剩餘額度、分類支出統計。
   - 支援由 Agent 透過自然語言解析（金額、品項、分類、備註）自動寫入帳本，並寫入對應單元測試。
3. **智能 Agent 與排程模組（`agent` + `scheduler`）**
   - 雙軌 LLM 介面實作（預設 OpenAI SDK + 選配 LiteLLM 切換開關）。
   - 人設（Persona）Markdown 編輯與載入、基礎長期記憶（用戶畫像）與 SQLite FTS5 對話檢索。
   - 對話自動建立/查詢日常排程、待辦事項與番茄鐘。
   - 基礎定時提醒任務（例如每日固定時間提醒記帳、排程到期通知）。
4. **統一 Web 控制中心（`frontend`）**
   - **總覽與記帳卡片**：今日/本月花費、剩餘預算、分類圓餅圖與快速手動/對話記帳。
   - **Agent 對話視窗**：串流對話、顯示 Tool Calling 執行結果（記帳成功卡片 / 排程建立卡片）。
   - **時間線與排程視圖**：參考時間軸統計概念，提供日/週/月事件分布與待辦管理。
   - **系統設定頁**：LLM 供應商與雙軌模式設定、Firefly 連線測試、人設管理、Cubic Gateway 連線狀態顯示。
5. **Cubic Gateway 協議層 + Web 端虛擬模擬器（取代盲寫硬體）**
   - 完成 `backend/app/cubic_gateway/` WebSocket Hub 與固定 JSON 狀態機契約（`docs/contracts/cubic_ws.md`）。
   - 在 Web UI 內建「虛擬 HoloCubic 模擬器」，完整測試四種狀態切換與事件推播：
     - **待機狀態**：時鐘、日期與待機狀態佔位。
     - **記帳彈窗狀態**：記帳瞬間自動彈出今日花費、剩餘預算與前 4 大分類統計/圓餅圖，數秒後自動退回待機。
     - **番茄鐘/計時狀態**：任務名稱、即時倒數與進度條。
     - **Agent 通知狀態**：排程到期提醒或最新對話摘要文字。

---

### Phase 2：實體硬體落地、隨身通道與長期智慧（拆為 2A 純軟體 / 2B 硬體到貨）
> **目標**：拆為兩條互不阻塞的子軌道——若 Phase 1 提早收工可先開發 **2A**；待兩週後 HoloCubic 到貨，立刻執行 **2B** 實機除錯。

#### Phase 2A：隨身通道與長期智慧（純軟體，不須等硬體）
- **Discord Bot 通道整合（`channels/discord`）**：
  - 透過 Discord Slash Commands 與私訊/頻道對話直接記帳、查帳、安排排程與閒聊。
  - 利用 Discord 無上限主動推播機制，發送 Embed 卡片通知（記帳提醒、行程提醒、番茄鐘結束通知）。
- **月度自動總結報表**：
  - 每月底由排程自動彙整 Firefly III 收支明細與 SQLite 日常時間線，生成個人財務與時間分配月報，同步推送至 Web 與 Discord。
- **語意向量檢索外掛（Optional Plugin）**：
  - 引入 `sqlite-vec` + 外部 Embedding API 設定頁，提供開關讓進階用戶啟用「模糊語意回憶原文」功能。

#### Phase 2B：HoloCubic 基礎顯示 App 實機落地（硬體到貨後啟動）
- **建立標準 `holocubic/package/` 目錄與一鍵區網推送腳本（`deploy.py`）**：呼叫固件原生 `PUT /api/system/fs/upload` 與 DevTools API 實現快速熱部署。
- **網路與資源生命週期實作**：實作穩定 WebSocket 客戶端連線（直連 Phase 1 已驗證的 `/ws/cubic`）、斷線重連機制，以及切頁/退出時的強制資源釋放（`timer:unregister`、`key.off`、`lv_font_free`）。
- **實作四種基礎顯示狀態與實體按鍵切換**（完整還原 Phase 1 虛擬模擬器的契約）：
  - **待機頁**：時鐘、日期與基礎待機圖示（預留未來像素動畫插槽）。
  - **記帳彈窗頁**：記帳觸發時顯示今日花費、剩餘預算與簡易分類統計/圓餅圖。
  - **番茄鐘/計時頁**：顯示任務名稱、剩餘時間與進度條。
  - **Agent 通知頁**：顯示最新提醒或對話摘要文字。

---

### Phase 3：HoloCubic 終極桌寵與語音互動（硬體生態擴充）
> **目標**：釋放 68 x 46 mm 螢幕與硬體感測器潛力，打造有靈魂的個人桌面夥伴。

- **HoloCubic 語音輸入**：
  - *Stage 3a（優先）*：按鍵說話（Push-to-Talk），透過 `i2s` 錄音經 WebSocket 傳回後端進行語音轉文字（STT），交由 Agent 處理並將結果顯示回螢幕。
  - *Stage 3b（探索）*：結合固件語音喚醒能力或擴充模組實現免按鍵喚醒。
- **待機桌寵與像素角色資源包（Pixel Girl）**：
  - 定義標準化動畫/圖片資源包規範（睡覺、發呆、開心、記帳驚訝等隨機切換狀態），方便社群自製與分享皮膚。
  - 利用 HoloCubic 原生 **`service_ui`（Service Canvas 服務畫布）**，實作如「小智助手」般在任意前景畫面（天氣、時鐘等）浮出像素角色與對話氣泡的效果。
- **音樂律動與音頻視覺化**：
  - *硬體獨立方案（優先）*：利用 HoloCubic 內建麥克風（`i2s` + `np`/FFT，參考官方 `Spectrum` 範例）感測環境音樂，自動切換跳舞動畫與頻譜條，不挑播放裝置。
  - *電腦連動方案（選配）*：提供極輕量宿主機小工具（不進 Docker），選配同步電腦播放中的曲目資訊。

---

## 5. 預期 Monorepo 目錄結構藍圖

為利於開源協作與 OpenClaw / Antigravity 管理（Windows 開發期置於 `C:\Users\user\.openclaw\workspace\projects\WASAT\`），預計採用以下清晰分層結構：

```text
WASAT/
├── docs/
│   ├── PROJECT_BLUEPRINT.md      # 本文件：專案規劃與路線圖
│   ├── DEV_SETUP_GUIDE.md        # Windows 優先與 Docker 開發指南
│   ├── ARCHITECTURE.md           # (下一步) 詳細系統架構、資料流與模組規範
│   └── contracts/                # (下一步) REST API 與 HoloCubic WebSocket JSON 契約定義
├── AGENT.md                      # (下一步) AI 開發憲法與品質紅線
├── .gitattributes                # 強制 LF 換行符，確保 Windows / WSL Git 同步無異常
├── .gitignore                    # 排除 .env、.venv、node_modules、*.db
├── infra/
│   ├── docker-compose.yml        # 正式編排（支援 --profile with-firefly 與直連既有 Firefly）
│   ├── docker-compose.dev.yml    # 開發專用 Firefly III 沙盒（Port 18080，保護真實帳本）
│   ├── Dockerfile.backend        # 後端建置檔
│   ├── Dockerfile.frontend       # 前端建置與靜態託管檔
│   └── .env.example              # 環境變數範本（嚴禁提交真實 .env）
├── backend/                      # Python + FastAPI（嚴禁出現 HTML/CSS）
│   ├── app/
│   │   ├── main.py               # FastAPI 入口
│   │   ├── core/                 # 設定、DB(SQLite)、安全與共用介面
│   │   ├── llm/                  # 雙軌 LLMClient (openai_client / litellm_client)
│   │   ├── finance/              # Firefly III REST API Adapter
│   │   ├── agent/                # 對話引擎、Tool Calling、人設與記憶檢索
│   │   ├── scheduler/            # APScheduler 排程、番茄鐘與定期整理任務
│   │   ├── cubic_gateway/        # (Phase 1) HoloCubic WebSocket Hub 與狀態推播
│   │   └── channels/             # (Phase 2A) Discord Bot 等外部通道 Adapter
│   ├── tests/                    # Pytest 單元、整合與契約測試
│   └── pyproject.toml            # 依賴管理（uv 管理，含 litellm / vector optional groups）
├── frontend/                     # Vite + React + Tailwind CSS (純 SPA)
│   ├── src/
│   │   ├── pages/                # 總覽、記帳、時間線、Agent、設定
│   │   ├── components/           # 共用 UI 與圖表元件
│   │   │   └── virtual-cubic/    # (Phase 1) 68x46mm 虛擬 HoloCubic 模擬器與按鍵測試面板
│   │   ├── api/                  # 型別安全的後端 API 與 WebSocket 呼叫層
│   │   └── stores/               # 前端狀態管理
│   └── package.json
├── holocubic/                    # (Phase 2B 實機落地) HoloCubic 專屬 Lua App
│   ├── package/
│   │   ├── app.info              # App 元資訊
│   │   ├── main.lua              # 主狀態機與入口
│   │   ├── net/                  # WebSocket 與重連管理
│   │   ├── views/                # 待機、記帳彈窗、番茄鐘、通知視圖模組
│   │   └── assets/               # 圖示、字體與未來像素動畫資源
│   └── deploy.py                 # 一鍵區網推送腳本 (/api/system/fs/upload)
└── README.md                     # 開源專案首頁與一鍵部署說明
```

---

## 6. 已知技術風險與預防對策

| 潛在風險 | 影響層面 | 預防與緩解對策 |
| :--- | :--- | :--- |
| **AI 開發導致架構腐化** | 程式碼再度出現前後端混寫、單檔過長、破壞既有模組 | 下一步制定嚴格的 `AGENT.md`：明訂契約先行、檔案行數上限、禁止後端拼接 HTML、每次修改前先輸出計畫與測試驗證。 |
| **開發測試汙染既有 Firefly 真實帳本** | AI 迴圈測試或腳本錯誤寫入大量假資料，毀損個人財務紀錄 | 開發期強制使用 `docker-compose.dev.yml` 的獨立沙盒（Port `18080`）或 Pytest Mock；並在 `AGENT.md` 禁止測試指令指向正式 Port。 |
| **硬體尚未到貨時盲寫嵌入式程式碼** | 在無法實機驗證下消耗大量時間與 GCP 點數，到貨後仍須大幅重寫 | 將實體 Lua App 移至 **Phase 2B**；Phase 1 僅落實 `cubic_gateway/` 契約並用 Web 端 **Virtual Cubic 模擬器** 視覺化驗證所有推播邏輯。 |
| **HoloCubic 記憶體與繪圖效能限制** | 圓餅圖繪製或 GIF/圖片過大導致設備重啟或卡頓 | 複雜統計全部由後端算好極簡 JSON（例如僅傳前 4 大分類比例與數值）再推送；Lua 端嚴格執行退出/切頁清理（`timer:unregister`、`lv_font_free` 等）。 |
| **Docker 隔離無法直接抓取電腦音訊** | 未來實作「播音樂跳舞」功能時受限 | 優先使用 HoloCubic 內建麥克風做環境音 FFT 偵測（完全跨平台且不依賴電腦）；電腦端媒體資訊僅作可選宿主機外掛。 |
| **開源新手部署門檻過高** | 使用者卡在 Firefly 設定或複雜套件安裝 | 提供支援 `profiles` 的 `docker-compose.yml`、預設免裝向量套件與免 LiteLLM 即可運作，並透過虛擬模擬器讓硬體成為純選配。 |

---

## 7. 雙向對齊檢核清單（請你確認與標註修改）

在你決定進入下一階段（產出 `ARCHITECTURE.md` 與 `AGENT.md`）之前，請幫忙核對以下幾點是否完全符合你的預期：

- [ ] **專案名稱與縮寫**：確認採用 **W.A.S.A.T.** (*Workflow, Accounting, Schedule & Ambient Terminal*)。
- [ ] **Phase 1 衝刺邊界（軟硬解耦）**：確認 Phase 1 聚焦在純軟體可測閉環——「Docker 開發沙盒 + Firefly III 記帳 + 排程/記憶 Agent + Vite/React 統一介面 + `cubic_gateway` 與 **Web 虛擬 HoloCubic 模擬器**」，不盲寫無法除錯的 Lua。
- [ ] **Phase 2 雙軌分流**：確認 Phase 2A（Discord Bot、月度自動總結、選配 `sqlite-vec`）可隨時接續開發，Phase 2B（HoloCubic 實體 Lua App 四態顯示與一鍵部署）等兩週後硬體到貨再實機落地。
- [ ] **技術棧與既有帳本保護**：確認後端 `FastAPI + SQLite (FTS5 預設 / sqlite-vec 選配)`、雙軌 LLM（預設 `openai SDK` + 選配 `LiteLLM`）、前端 `Vite + React + Tailwind`，且開發期一律連 `18080` 沙盒、正式自用改 `.env` 直連既有 Firefly。
- [ ] **長期擴充方向**：確認 Phase 3 保留語音輸入（PTT 優先）、Pixel Girl 像素資源包與 `service_ui` 浮層、環境音 FFT 跳舞律動。