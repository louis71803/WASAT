# W.A.S.A.T. 專案報告架構書（Project Blueprint）

> **W.A.S.A.T.** — **W**orkflow, **A**ccounting, **S**chedule & **A**mbient **T**erminal  
> 一套開源、自託管、模組化的個人生活智能體平台：結合專業複式記帳、日常排程與記憶管理、統一網頁中控台，並可選配實體桌面終端（HoloCubic）與隨身通訊機器人（Discord）。

- **文件用途**：確認專案願景、系統邊界、開源取捨策略、MVP 範圍與演進路線，作為 `ARCHITECTURE.md`（系統架構設計）與 `AGENTS.md`（AI 協作開發憲法）的基準文件。
- **文件狀態**：v1.3（Phase 1 MVP 開發完成；正式將 **Google Calendar & Tasks 選配聯動**、**人設對話式主動陪伴（選配 Worker 模型）** 與 **GitHub 風格習慣追蹤熱力圖** 整合納入 Phase 2A 路線圖）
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
4. **新手友善與進階可擴充並存**：預設開箱即用（單一 SQLite、OpenAI 相容 API、既有或一鍵部署 Firefly），進階功能（LiteLLM、語意向量檢索、Discord Bot、Google 同步、HoloCubic 進階互動）全部以選配模組或外掛形式掛載。
5. **AI 協作可維護性**：架構與目錄邊界清晰，確保未來交由 OpenClaw / Antigravity 持續開發與迭代時不會改 A 壞 B。

---

## 2. 三大開源參考專案的取捨與整合策略

考量三個專案橫跨不同語言（PHP、Python、Lua）且程式碼品質落差極大，本專案採取 **「黑盒服務 + 核心重寫 + 原生開發」** 策略，**不直接拼貼原始碼**：

| 來源專案 | 原始技術與現況 | W.A.S.A.T. 處理策略 | 保留 / 借鏡的精華 | 果斷捨棄的部分 |
| :--- | :--- | :--- | :--- | :--- |
| **Firefly III** | PHP 成熟專案、架構穩定 | **黑盒服務（零侵入）**<br>支援直連既有容器或透過 Docker Profile 一鍵啟動 | 複式記帳核心、多幣別與資產帳戶、標籤/分類/預算引擎、完整 REST JSON API | 不修改其 PHP/Blade 原始碼，不自行重造帳本底層，不由 AI 自動建立帳戶 |
| **Aggie (G4W)** | Python 混雜 JS/HTML/CSS 與大量膠水腳本 | **只讀不搬（汲取設計後重寫）**<br>改用 FastAPI + SQLite 乾淨重構 | `agent_loop.py` 與 `reflect/` 的反思與主動陪伴思路、`memory/` 帶歷史追蹤的用戶畫像、`sche_tasks/` 對話轉排程 Prompt、命名供應商與模型探測、人設 Markdown 分節注入、日/週/月時間線與統計視覺概念 | `desktop/` (`G4W.exe`/`pywebview`)、`tools/` Windows/WSL 腳本、`G4W-data/` 易出 Bug 的 `.json.lock` 鎖檔架構、`G4W-embedding/` 過重的 4–8 GB 本地 PyTorch、`simphtml.py`、`mykey.py`、微信 iLink 通道、生圖功能 |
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
|  (Vite + React + Tailwind)|  Google Cal & Tasks   |  (Lua + LVGL + WS/I2S)  |
|  + Virtual Cubic 模擬器    |                       |  (硬體到貨後直連同協議)  |
+-------------+-------------+-----------+-----------+------------+------------+
              | HTTP / SSE / WS         | Bot / OAuth API        | LAN WebSocket (主動連入)
==============v=========================v========================v=============
                      Docker Compose 統一運行環境 (Backend Host)
+-----------------------------------------------------------------------------+
|                     W.A.S.A.T. Core Backend (Python + FastAPI)              |
|  +------------------+  +------------------+  +---------------------------+  |
|  |   Agent Engine   |  | Scheduler Engine |  |   Cubic Gateway (WS Hub)  |  |
|  | - Dual LLM Layer |  | - APScheduler    |  | - State Machine Push      |  |
|  | - Tool Calling   |  | - Pomodoro Tick  |  | - Event Pop-up Triggers   |  |
|  | - Persona (MD)   |  | - Proactive Care |  | - Virtual/Real 雙端共用   |  |
|  | - (P2A) Worker   |  | - (P2A) Habits   |  | - (P3) Audio STT Stream   |  |
|  +--------+---------+  +--------+---------+  +-------------+-------------+  |
|           |                     |                          |                |
|  +--------v---------------------v--------------------------v-------------+  |
|  |  Finance Adapter  |  Memory & Data Layer (SQLite) | Integrations (P2A)|  |
|  |  (Firefly Client) |  - Structured Tables (WAL)    | - Discord Channel |  |
|  |  - HITL Drafts    |  - FTS5 Full-Text (Default)   | - Google Cal/Tasks|  |
|  |  - Multi-Currency |  - sqlite-vec (Optional)      |                   |  |
|  +--------+----------+-------------------------------+-------------------+  |
+-----------|-----------------------------------------------------------------+
            | REST JSON API + PAT (支援「開發沙盒 18080」與「既有真實 Firefly」雙軌切換)
            v
+-----------------------------------------------------------------------------+
|        Firefly III Container + DB (黑盒服務 / 支援 --profile with-firefly)   |
+-----------------------------------------------------------------------------+
```

### 3.2 各層核心技術選型決策

1. **部署底座與開發隔離**：`docker compose` + 雙軌 Firefly 策略（開發期跑 `infra/docker-compose.dev.yml` Port `18080` 沙盒；正式期跑 `infra/docker-compose.yml` 支援直連既有 Firefly 或 `--profile with-firefly` 一鍵全裝）。
2. **後端核心**：Python 3.11 + FastAPI + SQLite (`WAL` + `FTS5`) + `APScheduler` + 內部非同步 `EventBus`。雙軌 LLM 抽象層（預設 `openai` SDK + 選配 `LiteLLM`），支援命名供應商管理、`/v1/models` 探測與 LiteLLM YAML 匯入。
3. **統一前端介面**：Vite + React 18 + TypeScript (`strict: true`) + Tailwind CSS + Recharts + Zustand + 68×46mm `VirtualCubic` 模擬器。
4. **實體終端**：HoloCubic（68×46 mm，320×240，純 Lua + LVGL），透過反向 WebSocket `/ws/cubic` 與網頁模擬器 100% 共用契約。

---

## 4. 階段性功能規劃與演進路線（Roadmap）

### Phase 1：MVP 純軟體核心閉環（Milestone 0–5.6 已完成，Milestone 6 打包發佈 `v0.1.0`）
> **目標**：完成「Web UI <-> Agent 核心 <-> Firefly III（多幣別/HITL/轉帳/刪帳）& 排程番茄鐘 <-> Cubic Gateway & 網頁虛擬模擬器」完整閉環，並透過 Production Docker 打包發佈 `v0.1.0`。

- [x] **Milestone 0–5.6**：核心架構、SQLite WAL + FTS5、Firefly III 多幣別防呆與兩階段確認記帳、命名 LLM 供應商與模型探測、跨時區排程與即時番茄鐘、L1 長期偏好記憶、統一 React Dashboard 與虛擬 HoloCubic 模擬器。
- [ ] **Milestone 6（`v0.1.0` Docker 打包）**：`infra/Dockerfile.backend`、`infra/Dockerfile.frontend`、`infra/nginx.conf`、`infra/docker-compose.yml`（支援直連既有 Firefly 與 `--profile with-firefly`）與 MIT `LICENSE`。

---

### Phase 2：隨身通道、主動陪伴、習慣追蹤與硬體落地（拆為 2A 純軟體 / 2B 硬體到貨）

#### Phase 2A：隨身陪伴、習慣追蹤與外部整合（純軟體，不須等硬體）

1. **人設對話式主動陪伴引擎（Proactive Companion）**
   - **有溫度的對話式提醒（非死板系統通知）**：由 `APScheduler` 定時觸發（如久坐走動、喝水、近況詢問、睡前記帳回顧），呼叫 LLM 套用**當前啟用的人設（Persona）語氣與 L1 用戶畫像**生成自然對話訊息，直接寫入主對話串，並同步推播至 **Web 聊天室、HoloCubic (`AGENT_NOTIFY`) 與未來的 Discord Bot**。
   - **對話轉排程閉環**：當 Agent 主動問候「現在在忙什麼？」且使用者回覆後，Agent 可順勢協助建立/調整時間線排程或記錄習慣。
   - **成本控制與免打擾**：支援於設定頁指定選配的 **「背景 Worker 模型」**（預設沿用主模型，進階用戶可綁定本機 Ollama 或低成本 Flash 模型）；支援設定**免打擾時段（Quiet Hours）**與單條規則的開關/頻率。
2. **GitHub 風格習慣追蹤熱力圖（Habit Tracker）**
   - 支援建立長期習慣（如健身、讀書、喝水、早睡），記錄每日打卡次數/強度。
   - 前端提供 **GitHub 貢獻方格風格熱力圖（SVG Heatmap）** 與連續天數（Streak）統計。
   - **雙入口打卡**：除了網頁一鍵打卡，亦註冊 Agent 工具 `log_habit`，在聊天說「剛健身完 40 分鐘」即可自動亮綠格並觸發 HoloCubic 開心表情回饋。
3. **Google Calendar & Tasks 選配聯動（`backend/app/integrations/google/`）**
   - **定位**：補強外出手機原生檢視與系統級通知，免自製手機 App。
   - **資料對應**：`schedule_items`（`schedule` / `reminder`）↔ **Google Calendar**（帶完整 IANA 時區，自動相容愛爾蘭夏令時間）；`schedule_items`（`todo`）↔ **Google Tasks**。
   - **低侵入事件驅動**：獨立新增 `external_sync_links` 映射表（不汙染 `schedule_items`），透過 `core/events.py` 監聽 `ScheduleChangedEvent` / `ScheduleDeletedEvent` 即時推送，OAuth Token 複用 `app_settings` Fernet 加密；分兩步落地（先單向推送 W.A.S.A.T. → Google，再加 `APScheduler` 增量拉取達成雙向同步）。
   - **開源實戰提醒**：GCP OAuth 同意畫面若停留在「測試模式（Testing）」，`refresh_token` 每 7 天過期，文件需指引自託管用戶切換為 Production 模式。
4. **Discord Bot 通道整合（`channels/discord`）**
   - 支援私訊/Slash Command 直接記帳（含互動按鈕二次確認）、查帳、排程、打卡習慣，並接收人設主動陪伴推播。
5. **月度自動總結報表與選配擴充**
   - 每月底自動彙整 Firefly III 收支、時間線專注時數與習慣達成率生成月報。
   - 選配 `sqlite-vec` 語意向量檢索外掛與前端 `react-i18next` 多語系切換。

#### Phase 2B：HoloCubic 基礎顯示 App 實機落地（硬體到貨後啟動）
- 建立 `holocubic/package/`（`app.info` + `main.lua`）與一鍵區網推送腳本（`deploy.py`，呼叫 `/api/system/fs/upload`）。
- 直連 Phase 1 已驗證的 `/ws/cubic` 協議，實作四態顯示、外部中文字庫、長按防抖（僅 `LONG_START` 觸發）與退出資源釋放。

---

### Phase 3：HoloCubic 終極桌寵與語音互動（硬體生態擴充）
- **HoloCubic 語音輸入**：Push-to-Talk（`i2s` → WS → 後端 STT → Agent）。
- **待機桌寵與像素角色資源包（Pixel Girl）**：標準化皮膚規範與 `service_ui` 背景浮層對話氣泡。
- **音樂律動與音頻視覺化**：內建麥克風環境音 FFT 偵測（`Spectrum` 參考）驅動跳舞動畫與頻譜條。

---

## 5. Monorepo 目錄結構藍圖（與實作對齊）

```text
WASAT/
├── docs/
│   ├── PROJECT_BLUEPRINT.md      # 本文件：專案規劃與路線圖 (v1.3)
│   ├── ARCHITECTURE.md           # 詳細系統架構、資料流與模組契約 (v1.6)
│   ├── REFERENCE_AUDIT.md        # 開源參考稽核與 HoloCubic 硬體規格對照
│   ├── PROGRESS.md               # 極簡開發進度看板（供 AI 跨對話秒接進度）
│   ├── DEV_SETUP_GUIDE.md        # Windows / Conda 開發環境建置指南
│   └── LOCAL_RUN_GUIDE.md        # 本機開發啟動與驗收手冊
├── .gitattributes                # 強制 LF 換行符
├── .gitignore                    # 排除 .env、_references/、*.db、node_modules、*.tsbuildinfo
├── environment.yml               # Conda 跨平台一鍵環境檔（Python 3.11 + Node 20 + pnpm）
├── LICENSE                       # MIT License
├── README.md                     # 開源專案首頁（English）
├── infra/
│   ├── docker-compose.yml        # 正式編排（支援 --profile with-firefly 與直連既有 Firefly）
│   ├── docker-compose.dev.yml    # 開發專用 Firefly III 沙盒（Port 18080）
│   ├── Dockerfile.backend        # 後端建置檔
│   ├── Dockerfile.frontend       # 前端多階段建置 + Nginx 託管檔
│   ├── nginx.conf                # SPA 路由與 /api (SSE) + /ws 反向代理設定
│   └── .env.example              # 環境變數範本
├── backend/                      # Python + FastAPI（嚴禁 HTML/CSS、單檔 <= 300 行）
│   ├── requirements.txt          # 核心依賴
│   ├── requirements-optional.txt # 選配依賴（litellm, discord.py, sqlite-vec）
│   ├── requirements-dev.txt      # 測試與檢查工具（pytest, respx, ruff）
│   ├── tests/
│   └── app/
│       ├── main.py               # 極簡進入點（< 80 行）
│       ├── api_router.py         # 集中路由註冊
│       ├── core/                 # config, database, lifespan, security, events, schemas
│       ├── llm/                  # 雙軌 LLMClient + discovery (/v1/models, YAML)
│       ├── finance/              # Firefly III Adapter, HITL drafts, transfer, recent/delete
│       ├── agent/                # loop, tools, profile_tools, persona, memory
│       ├── scheduler/            # APScheduler, pomodoro, timeline
│       ├── cubic_gateway/        # /ws/cubic Hub 與四態狀態機
│       ├── settings/             # 全域設定與命名 LLM 供應商管理
│       ├── habits/               # (Phase 2A) 習慣追蹤與熱力圖資料
│       ├── proactive/            # (Phase 2A) 人設對話式主動陪伴引擎
│       ├── integrations/google/  # (Phase 2A) Google Calendar & Tasks 選配同步
│       └── channels/discord/     # (Phase 2A) Discord Bot 通道
├── frontend/                     # Vite + React + TypeScript (strict) + Tailwind CSS
└── holocubic/                    # (Phase 2B) HoloCubic 專屬 Lua + LVGL App
```

---

## 6. 已知技術風險與預防對策

| 潛在風險 | 影響層面 | 預防與緩解對策 |
| :--- | :--- | :--- |
| **AI 開發導致架構腐化** | 程式碼再度出現前後端混寫、單檔過長、破壞既有模組 | 嚴格執行 `AGENTS.md`：契約先行、單檔 <= 300 行、`main.py` < 80 行、每個 Milestone 獨立開新對話並跑 `ruff` / `pytest` / `tsc`。 |
| **開發測試汙染既有 Firefly 真實帳本** | 測試誤寫假資料毀損個人財務紀錄 | 開發期強制使用 `docker-compose.dev.yml`（Port `18080`）或 Mock；Agent 記帳強制走兩階段確認（HITL）與白名單校驗。 |
| **主動陪伴提醒過度消耗 LLM Token** | 背景定時觸發頻繁呼叫昂貴大模型 | 支援指定選配低成本/本機「背景 Worker 模型」，並提供免打擾時段（Quiet Hours）與頻率上限保護。 |
| **HoloCubic 記憶體與繪圖效能限制** | 圓餅圖繪製或中文字串切破導致設備異常 | 複雜統計全由後端算好極簡 JSON 並以 Unicode 字元數截斷；Lua 端嚴格執行資源釋放與長按防抖。 |