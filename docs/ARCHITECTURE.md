# W.A.S.A.T. 系統架構設計書（Architecture Specification）

> **專案名稱**：W.A.S.A.T. — Workflow, Accounting, Schedule & Ambient Terminal  
> **版本**：v2.0.1（完整無刪減版：保留 v2.0 全部規格與 JSON 契約，並依方案 A 對齊輕重依賴分離——將輕量 `discord.py` 納入核心 `requirements.txt` 實現 Docker 開箱即用，同時保留 lazy import 保護與 `INSTALL_OPTIONAL=false` 隔離重型選配 `litellm`/`sqlite-vec`）  
> **基準文件**：`docs/PROJECT_BLUEPRINT.md` (v1.3)、`docs/REFERENCE_AUDIT.md`、`docs/PHASE2A_ROADMAP.md`  
> **適用對象**：開發者、開源貢獻者，以及協作 AI（OpenClaw / Antigravity）

---

## 1. 架構總覽與模組依賴規則

W.A.S.A.T. 採用 **「模組化單體後端（Modular Monolith）＋ 內部事件匯流排（EventBus）＋ 純 SPA 前端 ＋ 反向 WebSocket 硬體閘道」** 架構。這能在保持單一專案好部署的同時，徹底杜絕跨模組循環依賴與義大利麵程式碼。

### 1.1 端到端資料流圖

```text
[Web Dashboard / Virtual Cubic]      [(P2A) Discord Bot]      [(P2B) HoloCubic HW]
       | HTTP REST / SSE / WS                | Bot API               | LAN WebSocket
=======v=====================================v=======================v=============
                          FastAPI Application (backend/app)
  +-----------------------------------------------------------------------------+
  |  API Routers (REST + SSE + /ws/cubic) — 僅負責驗證請求與序列化回傳             |
  +----------+-----------------------+-------------------------+----------------+
             |                       |                         |
             v                       v                         v
     +---------------+      +-----------------+      +-------------------+
     | agent/        |      | scheduler/      |      | finance/          |
     | - Loop & Tool |----->| - APScheduler   |      | - Firefly Adapter |---> Firefly III
     | - Persona     |----->| - Pomodoro Tick |      | - Draft & Confirm |     (REST API)
     | - Memory/FTS5 |      | - Timeline CRUD |      | - Tags / Transfer |
     +-------+-------+      +--------+--------+      +---------+---------+
             |                       |                         |
             v                       |                         |
     +---------------+               |                         |
     | llm/          |               +------------+------------+
     | - OpenAI SDK  |                            | Publish Domain Events
     | - (Opt)LiteLLM|                            v
     | - /models API |            +-------------------------------+
     +---------------+            |  core/events.py (EventBus)    |
                                  +---------------+---------------+
                                                  | Subscribe
                                                  v
                                  +-------------------------------+
                                  |  cubic_gateway/ & channels/   |
                                  |  - Cubic StateMachine & Hub   |
                                  |  - Discord Proactive Push     |
                                  +-------------------------------+
```

### 1.2 嚴格模組依賴矩陣（防循環引用）

| 模組 | 允許依賴的內部模組 | 嚴格禁止依賴 |
| :--- | :--- | :--- |
| `core/` | 無（最底層基礎設施） | 禁止 import 任何業務模組 |
| `llm/` | `core/` | `agent/`, `finance/`, `scheduler/`, `cubic_gateway/`, `habits/`, `proactive/`, `channels/` |
| `finance/` | `core/`（可向 `EventBus` 發佈事件） | `agent/`, `cubic_gateway/`, `scheduler/`, `habits/`, `proactive/`, `channels/` |
| `scheduler/` | `core/`（可向 `EventBus` 發佈事件） | `agent/`, `cubic_gateway/`, `proactive/`, `channels/` |
| `habits/` (P2A) | `core/`（可向 `EventBus` 發佈事件） | `agent/`, `cubic_gateway/`, `llm/`, `finance/`, `proactive/`, `channels/` |
| `agent/` | `core/`, `llm/`, `finance/`（透過 Tool）, `scheduler/`（透過 Tool）, `habits/`（透過 Tool） | `cubic_gateway/`, `channels/`（通知一律透過 `EventBus` 發佈） |
| `proactive/` (P2A) | `core/`, `llm/`, `agent/`（讀取人設、畫像與寫入主對話串）, `scheduler/`, `habits/`（讀取今日未完成習慣）, `finance/`（選配唯讀今日/本週摘要） | `cubic_gateway/`, `channels/`（一律透過 `EventBus` 推播） |
| `cubic_gateway/` | `core/`（訂閱 `EventBus` 並推播狀態） | `agent/`, `llm/`, `proactive/`, `channels/` |
| `integrations/` (P2A) | `core/`（訂閱 `EventBus`）, `scheduler/` | `agent/`, `llm/`, `cubic_gateway/`, `channels/` |
| `channels/` (P2A) | `core/`（訂閱 `EventBus`）, `agent/`, `scheduler/`, `finance/`, `habits/` | `cubic_gateway/`, `proactive/` |

> **設計核心**：當 `finance` 確認並寫入一筆帳、`habits` 完成一次打卡，或 `proactive` 生成一則人設問候，它們**不直接呼叫** `cubic_gateway` 或 `channels/discord`，而是向 `core/events.py` 發佈領域事件；由 `cubic_gateway` 與 `channels/discord` 各自監聽事件後同步推播給所有終端。

---

## 2. 後端模組設計（`backend/`）

後端採用 **Python 3.11+（Conda 環境 `wasat` ＋ `requirements.txt`）＋ FastAPI ＋ Pydantic v2 ＋ SQLite（`aiosqlite` / SQLAlchemy 2.0 Async）**。

### 2.1 目錄與檔案職責

```text
backend/
├── requirements.txt            # 核心必裝套件（FastAPI, Pydantic, aiosqlite, APScheduler, httpx, openai, cryptography, pyyaml, discord.py）
├── requirements-optional.txt   # 重型選配套件（litellm；M11 再啟用 sqlite-vec）
├── requirements-dev.txt        # 開發測試套件（pytest, pytest-asyncio, respx, ruff）
├── tests/                      # pytest 單元與 API 測試（全數使用記憶體 SQLite 與 Mock Firefly / Mock Discord）
└── app/
    ├── main.py                 # 極簡 FastAPI 進入點（< 80 行紅線）
    ├── api_router.py           # 集中掛載所有模組 Routers
    ├── core/
    │   ├── lifespan.py         # FastAPI Lifespan 啟停管理（DB / Scheduler / Proactive Jobs / CubicHub / DiscordBot）
    │   ├── config.py           # Pydantic BaseSettings（讀取 .env，全面使用 pathlib.Path）
    │   ├── database.py         # SQLite 連線管理、WAL 模式與 Schema/FTS5 初始化
    │   ├── security.py         # Fernet 對稱加密（資料庫內敏感 API Key / Bot Token 加解密與遮罩）
    │   ├── events.py           # 輕量級 Async EventBus（解耦各業務模組與終端推播）
    │   └── schemas.py          # 共用分頁、錯誤回應模型
    ├── llm/
    │   ├── base.py             # LLMClient 抽象介面與統一 Message/ToolCall 型別
    │   ├── openai_client.py    # 預設路徑：官方 openai AsyncOpenAI SDK（支援本機 Ollama / LiteLLM Proxy 免 Key）
    │   ├── litellm_client.py   # 進階選配：延遲載入 litellm（未安裝時優雅報錯，不影響啟動）
    │   ├── discovery.py        # 呼叫 GET {base_url}/models 探測模型清單，並解析 LiteLLM config.yaml
    │   └── factory.py          # 依據設定、啟用中供應商或指定 worker_provider_id 建立 LLMClient 實例
    ├── finance/
    │   ├── client.py           # Firefly III REST API v1 非同步封裝（分頁分類/標籤查詢、轉帳、刪除、Cash Account 預設與 422/503 分流）
    │   ├── schemas.py          # 交易、草稿確認（含 tags 與 validation_warnings）、帳戶幣別選項與分類摘要模型
    │   ├── drafts.py           # 兩階段記帳草稿 CRUD、白名單校驗、abs(amount) 容錯、未知分類清空、覆寫確認與取消
    │   ├── transactions.py     # 近期交易查詢（30 天上限、過濾初始餘額）與一鍵刪除錯帳服務
    │   ├── service.py          # 記帳寫入（支出/收入/轉帳）、依幣別統計聚合、發佈事件
    │   └── router.py           # /api/v1/finance/*
    ├── scheduler/
    │   ├── engine.py           # APScheduler AsyncIOScheduler 封裝（由 FastAPI lifespan 單一啟停，統一 UTC 比對）
    │   ├── pomodoro.py         # 番茄鐘狀態機 + 背景 1 秒非同步 Tick 迴圈，即時透過 EventBus 推播進度
    │   ├── service.py          # 排程、待辦、提醒 CRUD（預設 30 天視窗）與日/週/月時間線聚合
    │   ├── schemas.py          # 排程與時間線模型（含 max_delay_hours 過期保護視窗）
    │   └── router.py           # /api/v1/scheduler/* 與 /api/v1/timeline/*
    ├── habits/                 # (Phase 2A — M7) 習慣追蹤與熱力圖資料
    │   ├── schemas.py          # 習慣、打卡紀錄、Streak 與熱力圖格點模型
    │   ├── service.py          # 習慣 CRUD、依使用者時區打卡/撤銷與連續天數計算
    │   ├── heatmap.py          # 365 天 0..4 五階強度熱力圖聚合
    │   └── router.py           # /api/v1/habits/*
    ├── proactive/              # (Phase 2A — M8) 人設對話式主動陪伴與定期回顧引擎
    │   ├── schemas.py          # 陪伴規則（支援 interval/daily/weekly/monthly/cron）、免打擾與 Worker 設定模型
    │   ├── prompt_builder.py   # 生活上下文組裝器（人設、L1、時區、習慣、排程、Firefly 摘要）
    │   ├── service.py          # 規則 CRUD、跨午夜免打擾判斷、Worker LLM 生成與寫入主對話串
    │   ├── scheduler.py        # 將啟用中的 proactive_rules 同步註冊至 APScheduler
    │   └── router.py           # /api/v1/proactive/*
    ├── channels/               # (Phase 2A — M9 新增) 外部隨身通訊通道
    │   └── discord/
    │       ├── schemas.py      # Discord 設定、執行狀態與測試推播 Pydantic 模型
    │       ├── config.py       # 讀寫加密 Bot Token、Allowlist User ID、推播/對話頻道與啟用開關
    │       ├── views.py        # Embed 建構器與 HITL 互動按鈕（確認入帳 / 取消），延遲匯入 discord
    │       ├── commands.py     # 5 顆零 Token Slash Commands (/summary, /habit, /today, /pomo, /new) 與白名單守衛
    │       ├── manager.py      # 非同步 Bot 生命週期管理器（共用 FastAPI Event Loop、即時啟停、訂閱 ProactiveMessageEvent）
    │       └── router.py       # /api/v1/channels/discord/*
    ├── agent/
    │   ├── loop.py             # 受控對話迴圈（StepOutcome 明確退出判斷、max_steps=6 與 SSE 卡片推送）
    │   ├── conversations.py    # 歷史會話封存/隱藏、改名與刪除（100% 保護 L1 記憶）
    │   ├── tool_definitions.py # 工具 Schema 定義（含 tags、habits、L1 刪除）
    │   ├── tools.py            # 工具執行派發註冊表
    │   ├── profile_tools.py    # L1 長期用戶偏好寫入（save_user_preference）與精準刪除（delete_user_preference）
    │   ├── habit_tools.py      # log_habit 與 list_habits 工具實作
    │   ├── persona.py          # Markdown 人設完整 CRUD、語言自適應、初次對話提示與 Firefly 帳戶/幣別/分類/標籤上下文注入
    │   ├── memory.py           # L1 用戶畫像 CRUD（含 PATCH/DELETE 防汙染）+ FTS5/LIKE 全文檢索；預留 L2 VectorRetriever
    │   ├── schemas.py          # 對話請求/回應與 SSE 串流事件格式
    │   └── router.py           # /api/v1/agent/*
    ├── cubic_gateway/
    │   ├── protocol.py         # WebSocket 封包 Pydantic 模型（後端統一以 Unicode 字元數強制截斷）
    │   ├── state_machine.py    # 四態切換引擎（IDLE / FINANCE_POPUP / POMODORO / AGENT_NOTIFY）
    │   ├── hub.py              # 多連線 WS Manager + 背景週期性 IDLE 時鐘與下一日程刷新任務
    │   └── router.py           # /ws/cubic 與 /api/v1/cubic/*
    └── settings/
        ├── providers.py        # 命名 LLM 供應商設定檔 CRUD、切換啟用中供應商與 LiteLLM YAML 匯入
        ├── service.py          # 系統設定讀寫（LLM 設定、功能模組開關、時區、Firefly 連線測試、遮罩回傳）
        └── router.py           # /api/v1/settings/*
```

### 2.2 雙軌 LLM 抽象層、命名供應商與選配 Worker 路由（`llm/` + `settings/providers.py`）

為兼顧「開源新手開箱即用」、「本機模型（Ollama / LiteLLM Proxy）零摩擦接入」與「進階玩家多模型與背景成本控制」，所有上層邏輯一律只呼叫 `LLMClient`：

```python
class LLMClient(Protocol):
    async def chat(
        self,
        messages: list[dict],
        tools: list[dict] | None = None,
        temperature: float = 0.7,
    ) -> LLMResponse: ...

    async def stream_chat(
        self,
        messages: list[dict],
        tools: list[dict] | None = None,
        temperature: float = 0.7,
    ) -> AsyncIterator[LLMChunk]: ...

    async def test_connection(self) -> tuple[bool, str]: ...
```

- **路徑 A（`provider_mode = "openai_compatible"`，預設）**：使用 `openai.AsyncOpenAI(base_url=..., api_key=...)`，原生支援 OpenAI、DeepSeek、Gemini OpenAI 相容端點、**本機 Ollama（`http://localhost:11434/v1`）**與 **本機 LiteLLM Proxy（如 `http://127.0.0.1:8989/v1`）**。
- **路徑 B（`provider_mode = "litellm"`，選配）**：獨立列於 `backend/requirements-optional.txt`（需要時執行 `pip install -r requirements-optional.txt` 安裝），程式內以延遲 `import litellm` 載入，未安裝時預設環境可零報錯啟動；適用於直接在 Python 內呼叫原生 Claude / AWS Bedrock / Vertex AI 等非 OpenAI 相容協議。
- **本機端點免金鑰放行（v1.4 新增）**：當 `base_url` 指向 `localhost`、`127.0.0.1`、`::1` 或 `host.docker.internal` 時，若 `api_key` 為空，後端自動填入佔位字串（如 `"local-no-key"`），**嚴禁誤報 `LLM API key is not configured`**。
- **表單即時探測（Inline Probe，v1.4 新增）**：`POST /api/v1/settings/test-llm` 與 `POST /api/v1/settings/providers/fetch-models` 皆接受請求 body 直接傳入當下表單的 `base_url`、`api_key`、`provider_mode`、`model`（若傳入遮罩值或省略才回退讀取 SQLite 既有儲存值），讓使用者在儲存設定前即可先拉取模型與測試連通性。
- **命名供應商與模型探測（v1.4 新增，借鏡 Aggie 體驗並以 SQLite 取代 `mykey.py`）**：
  - 使用者可建立並命名多個供應商設定檔（如 `Local Ollama`、`Local LiteLLM Proxy`、`GCP Gemini`），一鍵切換啟用中供應商。
  - 透過 `GET {base_url}/models` 解析標準 OpenAI JSON（`{"data": [{"id": "..."}]}`）回傳可用模型清單，供前端下拉選單直接點選，無須手打模型 ID。
  - 支援貼上或匯入 **LiteLLM `config.yaml`**（以 `yaml.safe_load` 安全解析 `model_list[].model_name` 與可選 Proxy Base URL），自動建立/更新命名供應商並將可用模型寫入 `cached_models_json`。
- **選配背景 Worker 路由（v1.8 新增）**：`llm/factory.py` 提供 `get_llm_client_for_provider(provider_id: int | None)` 輔助函式；當 `proactive` 模組執行背景定時問候、定期回顧或未來背景整理任務時，優先依 `app_settings["worker_provider_id"]` 實例化指定的輕量／本機供應商（若未指定或已被刪除，自動平滑回退至當前啟用中的主供應商）。即時對話與工具呼叫維持統一由主供應商單一氣泡完成，避免雙 AI 同時回覆造成語氣割裂或雙倍 Token 消耗。

### 2.3 Firefly III 雙軌保護、多幣別、標籤與兩階段確認適配器（`finance/`）

- **零侵入原則與 80/20 邊界**：僅呼叫 Firefly III 官方 `/api/v1/` 端點（使用 `Authorization: Bearer <PAT>` 與 `Accept: application/json`）。**嚴禁由 Agent 自動建立 Firefly 帳戶或幣別**，重度設定（新建帳戶/預算/規則/月底正式對帳）留給 Firefly 原生網頁並由 Dashboard 提供快捷深連結：
  - `GET /api/v1/about`（連線測試與版本檢查）
  - `GET /api/v1/accounts?type=asset`（動態取得使用者所有扣款/資產帳戶與各自預設幣別）
  - `GET /api/v1/currencies`（動態取得已啟用幣別，如 `TWD`、`EUR`、`USD`）
  - `GET /api/v1/categories`（分頁完整拉取所有自訂分類，v2.0 確認）
  - `GET /api/v1/tags`（分頁完整拉取已建立標籤；無標籤時回傳 `[]`，前端自動隱藏標籤選單，v2.0 確認）
  - `POST /api/v1/transactions`（支援 `withdrawal` 支出、`deposit` 收入、`transfer` 帳戶間轉帳與選配 `tags`；`withdrawal` 留空 `destination_name` 時省略該欄位，交由 Firefly 自動套用內建 `Cash account`）
  - `GET /api/v1/transactions?start=YYYY-MM-DD&end=YYYY-MM-DD&type=...`（查今日/本月明細與近期交易；近期日常清單上限為 `today + 30 days` 並過濾 `opening balance` 初始餘額）
  - `DELETE /api/v1/transactions/{id}`（近期交易一鍵刪除錯帳）
  - `GET /api/v1/budgets` 與 `/api/v1/available-budgets`（查本月總預算與剩餘額度）
- **多幣別防呆統計與表單自動同步**：
  - 嚴禁將不同幣別金額（例如 `280 TWD` 與 `4.5 EUR`）直接相加。
  - `GET /api/v1/finance/summary?range=today|month&currency=TWD` 支援指定幣別；未指定時取預設/首個啟用幣別，並在回應附上 `currency` 與 `available_currencies` 清單供前端切換檢視。
  - **手動記帳表單同步鐵律**：前端 `QuickExpenseForm` 載入 `/api/v1/finance/options` 後，立即將預設帳戶設為第一個可用帳戶並同步其 `currency_code`；分類選單永遠包含首位空白選項 `（未分類）`；標籤多選膠囊僅於 `options.tags.length > 0` 時顯示。
- **兩階段記帳確認（Human-in-the-Loop, HITL）與防呆校驗**：
  - **原則**：透過 Agent（含 Web 與 Discord）自然語言記帳時，**禁止第一輪直接寫入 Firefly III**；整體確認流程控制在**最多 2 輪對話**。
  - **System Prompt 動態上下文注入**：組裝 Agent System Prompt 時，自動注入 Firefly 可用資產帳戶（含幣別）、幣別、分類與標籤摘要，並指示優先遵循 L1 用戶畫像中的個人記帳習慣。
  - **白名單嚴格校驗與正數容錯**：`propose_transaction` 自動將金額做 `abs(amount)` 容錯；若帳戶或幣別不在 Firefly 清單則附上 `validation_warnings` 與 `is_valid=False`；若傳入不存在的 `category` 則清空為 `""`，未知 `tags` 則自動過濾。
  - **前端與 Discord 禁止靜默竄改**：缺失有效帳戶或幣別時顯示紅框警告並鎖定確認鈕，直到修正。
- **錯誤分流與降級容錯**：
  - 上游 Firefly 回傳 `422` → 回傳明確 HTTP `422` 與詳細原因。
  - Firefly 未設定或連線逾時 → 回傳結構化 `FireflyUnavailableError`（HTTP `503`），**絕不導致 W.A.S.A.T. 主服務崩潰**。

### 2.4 Agent 語言自適應、人設 CRUD 與 L1 長期偏好防汙染管理

- **語言自適應（不綁死單一語系）**：預設人設明確指示 **「自動跟隨使用者輸入的語言回覆（Match the user's language）」**。
- **人設完整生命週期與初次引導**：維持單一預設人設（`W.A.S.A.T. Default Butler`），提供完整的 **新增（`POST`）、編輯/切換（`PUT`）與刪除（`DELETE`，禁止刪最後一筆）**，並於首度對話結尾溫和提醒可自訂人設。
- **L1 偏好寫入與防汙染刪除**：提供 `save_user_preference` 與 `delete_user_preference` 雙工具，以及前端「L1 畫像」面板行內編輯（`PATCH /api/v1/agent/memory/profile/{fact_id}`）與刪除（`DELETE /api/v1/agent/memory/profile/{fact_id}`），徹底避免錯誤或重複記憶長期汙染系統。

---

## 3. SQLite 單一核心資料庫設計

所有 W.A.S.A.T. 自有資料集中儲存於單一 SQLite 檔案（預設 `data/wasat.db`），啟動時強制執行：
- `PRAGMA journal_mode=WAL;`（支援併發讀寫，徹底根治 Aggie `.json.lock` 與 Port 鎖死問題）
- `PRAGMA foreign_keys=ON;`
- `PRAGMA busy_timeout=5000;`

### 3.1 核心資料表（Phase 1 + M7 + M8 + M8.1 + M9）

| 資料表 | 用途 | 關鍵欄位 |
| :--- | :--- | :--- |
| `app_settings` | 系統與全域設定（含功能模組開關、主動陪伴免打擾與 `worker_provider_id`，以及 **M9 Discord Bot 設定：`discord_enabled`、`discord_bot_token`（加密）、`discord_allowed_user_id`、`discord_notify_channel_id`、`discord_chat_channel_id`**） | `key` (PK), `value` (TEXT), `is_secret` (BOOL, 加密存放), `updated_at` |
| `llm_providers` | 命名 LLM 供應商設定檔 | `id` (PK), `name` (UNIQUE), `provider_mode` (`openai_compatible`/`litellm`), `base_url`, `api_key_encrypted`, `default_model`, `cached_models_json`, `is_active` (BOOL), `created_at`, `updated_at` |
| `personas` | 人設 Markdown（支援完整 CRUD） | `id` (PK), `name`, `content_md`, `is_active` (BOOL), `updated_at` |
| `conversations` | 對話執行緒（Web / Discord 各自獨立或共享記憶） | `id` (PK), `title`, `channel` (`web`/`discord`/`cubic`), `is_archived` (INT DEFAULT 0), `created_at`, `updated_at` |
| `messages` | 對話訊息與工具紀錄 | `id` (PK), `conversation_id` (FK), `role` (`user`/`assistant`/`tool`), `content`, `tool_calls_json`, `created_at` |
| `messages_fts` | **FTS5 全文檢索虛擬表** | 以 Trigger 與 `messages.content` 同步（`trigram` tokenizer；1–2 字 CJK 自動降級 `LIKE`），提供預設零依賴關鍵字記憶回溯 |
| `user_profile_facts` | 長期用戶畫像（帶變更歷史，支援行內編輯與刪除） | `id` (PK), `category`, `fact_key`, `fact_value`, `previous_value`, `source_message_id` (NULLABLE，刪會話時置 NULL 保護), `updated_at` |
| `schedule_items` | 排程、待辦、提醒與時間線事件 | `id` (PK), `kind` (`schedule`/`todo`/`reminder`), `title`, `description`, `category`, `start_at`, `end_at`, `status` (`pending`/`done`/`cancelled`), `remind_at`, `max_delay_hours` (INT, 預設 `2`), `notified_at`, `created_at` |
| `pomodoro_sessions` | 番茄鐘紀錄（同步寫入時間線） | `id` (PK), `task_title`, `duration_sec`, `elapsed_sec`, `status` (`running`/`paused`/`completed`/`aborted`), `started_at`, `ended_at` |
| `transaction_drafts` | **記帳待確認草稿（HITL，Web 與 Discord 共用）** | `id` (PK), `conversation_id` (NULLABLE), `title`, `amount`, `currency`, `tx_type`, `source_name`, `destination_name`, `category`, `tags_json` (TEXT DEFAULT `'[]'`), `tx_date`, `status` (`pending`/`confirmed`/`cancelled`), `firefly_tx_id`, `created_at`, `updated_at` |
| `habits` | 習慣追蹤定義（M7） | `id` (PK), `name` (UNIQUE), `icon`, `color` (Hex, 預設 `#22C55E`), `unit` (如 `次`/`分鐘`), `target_per_day` (INT DEFAULT 1), `archived` (INT DEFAULT 0), `created_at` |
| `habit_logs` | 每日習慣打卡紀錄（M7） | `id` (PK), `habit_id` (FK → `habits.id` ON DELETE CASCADE), `log_date` (`YYYY-MM-DD`, 使用者當地時區日期), `count` (INT DEFAULT 1), `note`, `created_at` |
| `proactive_rules` | 人設主動陪伴與定期回顧規則（M8） | `id` (PK), `name`, `rule_type`, `trigger_type` (`interval`/`daily`/`weekly`/`monthly`/`cron`), `interval_minutes`, `time_of_day`, `day_of_week`, `day_of_month`, `cron_expr`, `prompt_hint`, `enabled` (INT DEFAULT 0), `last_triggered_at`, `created_at`, `updated_at` |

> **後續 Phase 2A 預留表（M10–M12）**：`external_sync_links`（M10/M12）、`diary_entries`（M11 選配日記）、`monthly_reports`（M11）、`memory_embeddings`（M11 `sqlite-vec`），詳見第 7 節。

---

## 4. API 與 WebSocket 契約規範（Contracts）

### 4.1 REST API 端點總覽（前綴 `/api/v1`）

| 模組 | 方法與路徑 | 功能說明 |
| :--- | :--- | :--- |
| **Health** | `GET /health` | 服務健康狀態、`env`（`development`/`production`）、脫敏 `firefly_target`、Firefly 連線狀態、已連線終端數量 |
| **Settings** | `GET /settings` / `PUT /settings` | 讀取（API Key 遮罩）與更新 LLM / Firefly / 時區 / 使用者稱呼 / 功能模組開關（`feature_*_enabled`） |
| **Settings** | `POST /settings/test-llm` / `POST /settings/test-firefly` | 測試連通性（`test-llm` 支援直接帶入未儲存表單欄位與本機免 Key） |
| **LLM Providers** | `GET /settings/providers` / `POST /settings/providers`<br>`PUT /settings/providers/{id}` / `DELETE /settings/providers/{id}`<br>`POST /settings/providers/{id}/activate` | 命名供應商設定檔 CRUD、金鑰加密遮罩，以及一鍵切換啟用中供應商 |
| **Model Discovery** | `POST /settings/providers/fetch-models` | 呼叫 `GET {base_url}/models` 解析 OpenAI 相容 JSON 模型清單（相容 Ollama / LiteLLM Proxy / OpenAI） |
| **LiteLLM Import** | `POST /settings/providers/import-litellm-yaml` | 安全解析 LiteLLM `config.yaml`，萃取 `model_list` 與 Proxy URL 並建立/更新命名供應商 |
| **Finance** | `GET /finance/options` | 取得 Firefly III 啟用中的資產帳戶（含各自幣別）、幣別、完整分頁分類與選配標籤清單 |
| **Finance** | `GET /finance/summary?range=today\|month&currency=` | 依指定幣別取得今日花費、本月花費、剩餘預算、前 4 大分類與可用幣別列表 |
| **Finance** | `POST /finance/transactions` | 手動表單直接記帳（支援 `withdrawal`/`deposit`/`transfer` 與 `tags`，寫入並觸發 `TransactionRecordedEvent`） |
| **Finance** | `GET /finance/transactions/recent?limit=10`<br>`DELETE /finance/transactions/{tx_id}` | 取得近期交易清單（30 天視窗、過濾初始餘額）與一鍵刪除錯帳 |
| **Finance Drafts** | `GET /finance/drafts?status=pending` / `POST /finance/drafts` | 列出待確認草稿 / 建立待確認記帳草稿（含 `tags` 與 `validation_warnings`） |
| **Finance Drafts** | `POST /finance/drafts/{id}/confirm` / `POST /finance/drafts/{id}/cancel` | 確認草稿（支援帶入帳戶/幣別/金額/分類/標籤覆寫）並寫入 Firefly III，或取消草稿 |
| **Agent** | `POST /agent/chat` | 與 Agent 對話（支援 SSE 串流、Tool 執行卡片與 `transaction_draft` 二次確認卡片） |
| **Agent** | `GET /agent/conversations?include_archived=false`<br>`GET /PATCH /DELETE /agent/conversations/{id}` | 對話列表、歷史訊息、封存/改名與安全刪除（100% 保護 L1 記憶） |
| **Agent** | `GET/POST /agent/personas`<br>`PUT/DELETE /agent/personas/{id}` | 人設列表、新增自訂人設、編輯/切換啟用與刪除人設（禁止刪最後一筆） |
| **Agent** | `GET /agent/memory/profile` · `PATCH/DELETE /agent/memory/profile/{id}`<br>`GET /agent/memory/search?q=` | 用戶畫像瀏覽、行內編輯與刪除防汙染，以及 FTS5/LIKE 記憶檢索 |
| **Scheduler** | `GET/POST/PATCH/DELETE /scheduler/items` | 排程、待辦與提醒 CRUD（預設 30 天即將到來視窗） |
| **Scheduler** | `GET /timeline?view=day\|week\|month&date=YYYY-MM-DD` | 日/週/月時間線事件列表、分類耗時佔比與趨勢統計 |
| **Pomodoro** | `POST /scheduler/pomodoro/start\|pause\|resume\|stop` / `GET /scheduler/pomodoro/current` | 控制與查詢目前番茄鐘狀態 |
| **Habits (M7)** | `GET/POST /habits` · `PATCH/DELETE /habits/{id}`<br>`POST /habits/{id}/log` · `DELETE /habits/logs/{log_id}`<br>`GET /habits/heatmap?days=365&habit_id=` | 習慣 CRUD、依使用者時區打卡/撤銷、連續天數（Streak）與 GitHub 風格熱力圖資料 |
| **Proactive (M8)** | `GET/PUT /proactive/config`<br>`GET/POST /proactive/rules` · `PATCH/DELETE /proactive/rules/{id}`<br>`POST /proactive/rules/{id}/trigger` | 主動陪伴全域設定（免打擾時段、選配 Worker 模型）、日/週/月陪伴與回顧規則 CRUD 與試跑端點 |
| **Discord (M9)** | `GET /channels/discord/status` · `PUT /channels/discord/config`<br>`POST /channels/discord/start` · `POST /channels/discord/stop`<br>`POST /channels/discord/test-notify` | Discord Bot 執行狀態、加密設定更新、免重啟即時啟停開關與發送測試推播 |
| **Cubic** | `GET /cubic/status` / `POST /cubic/simulate` | 查看已連線終端（虛擬/實體）並支援手動觸發測試畫面 |

---

### 4.2 Cubic 終端 WebSocket 協議契約（`/ws/cubic`）

> **核心原則**：本協議由 **Phase 1 網頁虛擬模擬器（`VirtualCubic`）** 與 **Phase 2B 實體 HoloCubic（320×240, Lua + LVGL）** 100% 共用。
> **Unicode 截斷鐵律（Milestone 0 審計納入）**：所有字數上限皆以 **Unicode Code Points (`len(str)`)** 計算，並由後端 `cubic_gateway/protocol.py` 在推播前統一強制截斷（超長補 `…`），避免 Lua 原生 `#str` 按 UTF-8 Byte 切破中文字。

#### A. 客戶端連線握手（Client → Server）

```json
{
  "type": "hello",
  "client_type": "virtual_web",
  "device_id": "web-sim-01",
  "capabilities": ["display", "keys"]
}
```

*(實體硬體上線時 `client_type` 為 `"holocubic_hw"`)*

#### B. 伺服器狀態推播（Server → Client）

所有推播採用統一外殼，依 `state` 切換畫面：

```json
{
  "type": "state_update",
  "state": "IDLE | FINANCE_POPUP | POMODORO | AGENT_NOTIFY",
  "ttl_sec": 12,
  "timestamp": 1765369440,
  "payload": {}
}
```

- `ttl_sec`：`0` 表示持續顯示直到下一個事件；大於 `0`（例如 `12`）表示顯示 N 秒後由客戶端自動退回 `IDLE`。

**四種狀態的 `payload` 規格（硬上限保護）**：

1. **`IDLE`（待機狀態）**

```json
{
  "time_str": "20:24",
  "date_str": "12/10 THU",
  "mood": "sleepy",
  "next_event": "21:00 記帳回顧",
  "unread_count": 0
}
```

*(欄位限制：`mood` 列舉 `idle|sleepy|happy|focus|music`；`next_event` ≤ 24 字元)*

2. **`FINANCE_POPUP`（記帳完成彈窗，`ttl_sec = 12`）**

```json
{
  "last_tx": {
    "title": "晚餐拉麵",
    "amount": 280,
    "category": "餐飲",
    "currency": "TWD"
  },
  "today_spent": 430,
  "month_budget": 15000,
  "month_remaining": 9240,
  "top_categories": [
    { "name": "餐飲", "amount": 3200, "pct": 55, "color": "#F97316" },
    { "name": "交通", "amount": 1100, "pct": 19, "color": "#3B82F6" },
    { "name": "娛樂", "amount": 900, "pct": 16, "color": "#A855F7" },
    { "name": "其他", "amount": 560, "pct": 10, "color": "#64748B" }
  ]
}
```

*(硬上限保護：`top_categories` 最多 4 筆，其餘由後端合併為「其他」；`last_tx.title` ≤ 16 字元；`last_tx.category` 與 `top_categories[i].name` ≤ 8 字元。色碼維持 CSS Hex `"#RRGGBB"` 供 React 使用，Phase 2B Lua 端以 `tonumber(color:sub(2), 16)` 轉為 LVGL 整數色碼)*

3. **`POMODORO`（番茄鐘進行中，`ttl_sec = 0`）**

```json
{
  "task_title": "開發 W.A.S.A.T. 後端",
  "remaining_sec": 1140,
  "total_sec": 1500,
  "progress_pct": 24,
  "status": "running"
}
```

*(硬上限：`task_title` ≤ 20 字元)*

4. **`AGENT_NOTIFY`（提醒 / 主動陪伴 / 對話摘要彈窗，`ttl_sec = 15`）**

```json
{
  "level": "reminder",
  "title": "每日記帳提醒",
  "message": "今天還沒記錄午餐和晚餐喔，要現在幫你記一筆嗎？",
  "avatar_mood": "happy"
}
```

*(硬上限：`title` ≤ 16 字元，`message` ≤ 60 字元)*

#### C. 客戶端按鍵與確認回傳（Client → Server）

```json
{
  "type": "key_event",
  "key": "LEFT | RIGHT | UP | DOWN | HOME",
  "action": "SHORT | LONG"
}
```

- **預設按鍵語意**：`LEFT`/`RIGHT` 手動切換檢視頁、`HOME`（短按）立即關閉彈窗回 `IDLE`、`UP`/`DOWN` 在番茄鐘頁控制暫停/繼續或在通知頁標記已讀。
- **實體長按防抖（Phase 2B）**：Lua 端僅在 `key.LONG_START` 發送一次 `"LONG"`，忽略每 200ms 重複觸發的 `key.LONG_REPEAT` 與 `key.LONG_END`。

#### D. 心跳機制

- Client 每 `30s` 發送 `{"type": "ping"}`，Server 回覆 `{"type": "pong", "timestamp": ...}`；斷線時 Client 採指數退避重連（1s → 2s → 5s → 最大 15s）。

#### E. 即時同步防呆規範（v1.4 新增）

1. **IDLE 時鐘與下一日程自動刷新**：
   - 後端 `cubic_gateway/hub.py` 在啟動時註冊背景週期任務（每 **10 秒**檢查一次）：當目前處於 `IDLE` 狀態且使用者時區下的 `time_str`、`date_str` 或 SQLite 最近一筆未完成排程 `next_event` 有變動時，主動向所有已連線終端廣播最新 `IDLE` 封包；新終端完成 `hello` 握手當下亦立即推播最新狀態。
   - 前端 `IdleView.tsx` 亦在本地補上每秒時鐘刷新備援，確保不會停留在過時時間。
2. **番茄鐘 1 秒即時倒數同步**：
   - 後端 `scheduler/pomodoro.py` 啟動番茄鐘後啟動背景非同步 `asyncio.Task` 迴圈，**每 1 秒更新 `elapsed_sec` / `remaining_sec` 並透過 EventBus 發佈 `PomodoroUpdatedEvent`**（暫停/中止時安全取消 task；自然歸零時標記 `completed`、寫入 `pomodoro_sessions` 並發佈完成通知）。
   - `cubic_gateway/hub.py` 訂閱 `PomodoroUpdatedEvent` 即時廣播 `POMODORO` 封包；前端 `TimelinePage` 亦同步即時倒數，切換頁面回來仍保持同步。
3. **前端全域持久 WebSocket 連線**：
   - `/ws/cubic` 連線啟動與生命週期必須掛載於最頂層 `App.tsx`（而非僅掛載在 `DashboardPage`），確保跨頁操作番茄鐘與記帳時連線不斷線、狀態零延遲同步。

---

## 5. 前端架構設計（`frontend/`）

前端採用 **Vite ＋ React 18+ ＋ TypeScript（嚴格模式）＋ Tailwind CSS ＋ Recharts ＋ Zustand ＋ lucide-react**，打包為純靜態 SPA。

### 5.1 目錄結構

```text
frontend/src/
├── main.tsx
├── App.tsx                         # 路由、全域版面、頂層 /ws/cubic 持久連線、環境模式同步與主動陪伴浮動 Toast
├── api/
│   ├── client.ts                   # 統一 fetch / 錯誤攔截 / BaseURL 封裝
│   ├── finance.ts                  # 記帳、帳戶/幣別/分類/標籤選項、近期交易刪除與草稿確認 API
│   ├── agent.ts                    # 對話 SSE 串流、會話封存/刪除、人設 CRUD、L1 記憶編輯刪除 API
│   ├── scheduler.ts                # 排程、時間線與番茄鐘 API
│   ├── habits.ts                   # 習慣 CRUD、打卡與熱力圖 API
│   ├── proactive.ts                # (M8) 主動陪伴設定、規則 CRUD 與立即試跑 API
│   ├── discord.ts                  # (M9 新增) Discord Bot 狀態、設定、即時啟停與測試推播 API
│   ├── settings.ts                 # 全域設定、功能模組開關、命名 LLM 供應商、/fetch-models 與 YAML 匯入 API
│   └── cubicWs.ts                  # /ws/cubic WebSocket Client（含指數退避重連與 30s 心跳）
├── stores/
│   ├── useCubicStore.ts            # 虛擬終端即時狀態、全域連線狀態與 TTL 倒數
│   └── useAppStore.ts              # 系統設定狀態、主題（深/淺色）、appEnv (DEV/PROD) 與功能模組開關狀態
├── components/
│   ├── layout/                     # Navbar (含 DEV/PROD 標章與依模組開關隱藏頁籤), StatusBadges, ProactiveToast
│   ├── finance/                    # QuickExpenseForm, TagSelector, CategoryDonutCard, RecentTransactionsCard
│   ├── agent/                      # ChatMessageBubble, ConversationSidebar, AgentChatInput, DraftConfirmCard, AgentMemoryPanel, ProfileFactCard, PersonaEditorModal
│   ├── timeline/                   # TimelineCharts（日/週/月統計圓餅圖與柱狀圖）
│   ├── habits/                     # HabitHeatmap（純 SVG 固定高度防閃動）, HabitCard, HabitFormModal
│   ├── settings/                   # LlmProviderPanel, FeatureModulesPanel, ProactiveCompanionPanel, DiscordChannelPanel (M9), CubicSimulatorCard
│   └── virtual-cubic/              # 68×46mm (aspect-[68/46]) 虛擬 HoloCubic 模擬器
│       ├── VirtualCubicFrame.tsx   # 外框 + 5 顆模擬實體鍵 (L/R/U/D/HOME)
│       ├── IdleView.tsx            # 待機時鐘（含本地即時同步）與下一行程
│       ├── FinancePopupView.tsx    # 今日花費、剩餘預算、4 分類圓餅圖
│       ├── PomodoroView.tsx        # 任務與即時倒數進度條
│       └── AgentNotifyView.tsx     # 提醒與對話氣泡
└── pages/
    ├── DashboardPage.tsx           # 總覽：多幣別切換卡片 + 快速記帳(含轉帳/標籤) + 近期交易刪除 + Firefly 快捷連結 + VirtualCubic
    ├── AgentPage.tsx               # 對話視窗、會話隱藏/刪除、人設 CRUD Modal 與 L1 記憶防汙染面板
    ├── TimelinePage.tsx            # 日/週/月時間線視圖、統計圖表、即時番茄鐘與待辦清單
    ├── HabitsPage.tsx              # 習慣清單打卡、連續天數 (Streak) 與 52 週 GitHub 風格熱力圖
    └── SettingsPage.tsx            # 功能模組開關、LLM 供應商、主動陪伴、Discord Bot 設定面板 (M9)、Firefly 與終端測試
```

### 5.2 多語系（i18n）輕量策略（防 Token 浪費原則）

- **不自製 `scan_i18n.py` 掃描腳本**：避免重蹈舊式腳本維護成本高、消耗大量 AI Token 的覆轍。
- **前後端職責分離**：
  - **後端**：所有 API 欄位名、系統日誌與錯誤代碼（如 `FIREFLY_UNAVAILABLE`）維持純英文；使用者資料（記帳品項、排程、習慣、人設、對話）原生支援完整 UTF-8。
  - **前端**：Phase 1 與 Phase 2A 核心開發期維持單一清晰 UI 語言；待所有 Phase 2A 頁面穩定後再於選配 M13 導入 `react-i18next`。

---

## 6. 基礎設施與部署架構（`infra/`）

### 6.1 兩種 Compose 檔案的明確分工與輕重選配套件支援

1. **`infra/docker-compose.dev.yml`（開發期專用）**：
   - 僅啟動隔離的 `wasat-firefly-dev`（對映本機 Port **`18080`**）與獨立資料庫 `wasat-firefly-dev-db`（Volume: `wasat_dev_firefly_db`）。
   - **完全不碰宿主機原本運行的 `firefly-iii` 容器與資料卷**。
   - 後端直接於 Conda 環境啟動熱重載：`conda activate wasat` → `uvicorn app.main:app --app-dir backend --reload --port 8000`；前端使用 `pnpm dev`。
2. **`infra/docker-compose.yml`（正式自用與開源發佈，v0.2.0+）**：
   - **輕重分離（方案 A）**：輕量 `discord.py>=2.4.0` 列於核心 `backend/requirements.txt`，讓 Docker 用戶開箱就能直接在網頁設定頁啟用 Discord Bot；重型選配（`litellm` 與未來 `sqlite-vec`）獨立於 `backend/requirements-optional.txt`。
   - `infra/Dockerfile.backend` 支援選配建置參數 **`ARG INSTALL_OPTIONAL=false`**，並於 `infra/docker-compose.yml` 的 `wasat-backend.build.args` 接上 `INSTALL_OPTIONAL: ${INSTALL_OPTIONAL:-false}`（預設維持輕量；需要原生 LiteLLM SDK / 未來 `sqlite-vec` 時於 `.env` 設 `INSTALL_OPTIONAL=true` 後重建即可）。
   - 預設啟動 `wasat-backend`（僅對容器內網 `expose: ["8000"]`，不佔用宿主機 Port `8000`；掛載 `../data:/app/data` 與 `../.env:/app/.env:ro`）與 `wasat-frontend`（Port `3000` / Nginx 反向代理 `/api` 與 `/ws` 至後端）。
   - 透過 `extra_hosts: ["host.docker.internal:host-gateway"]` 確保容器內的後端可直接連線至宿主機既有的 Firefly III、本機 Ollama 或 LiteLLM Proxy。
   - 透過 `profiles: ["with-firefly"]` 選配啟動內建 Firefly III。

### 6.2 跨平台路徑與環境變數規範

- 所有檔案路徑在 Python 中一律使用 `pathlib.Path`，嚴禁硬編碼反斜線 `\` 或磁碟機代號（如 `C:\`）。
- 敏感設定僅存於 `.env`（不入 Git）或透過 `core/security.py` 加密後存於 SQLite；`GET /api/v1/settings`、`GET /api/v1/channels/discord/status` 與供應商清單回傳金鑰時一律遮罩。

---

## 7. Phase 2A 擴充契約（M7/M8/M8.1 已完成；v2.0.1 詳定 M9，預留 M10–M12）

為確保 Phase 2A 維持低耦合與零重寫，所有新模組皆以增量外掛形式對接現有 `EventBus` 與 SQLite：

### 7.1 Milestone 7 — GitHub 風格習慣追蹤熱力圖（已完成）
- 已完成 `habits` / `habit_logs` 表、IANA 時區打卡與 Streak、`HabitLoggedEvent` 推播至 Cubic、Agent `list_habits` / `log_habit` 工具、獨立 `HabitsPage` 純 SVG 熱力圖，以及固定高度防懸停閃動修正。

### 7.2 Milestone 8 & 8.1 — 人設主動陪伴、功能開關、Firefly Tags 與 L1 管理（已完成）
- 已完成 `proactive/`（支援 `interval/daily/weekly/monthly/cron`、跨午夜免打擾、選配 Worker LLM、4 筆預設停用範本）、設定頁功能模組開關、人設 CRUD 與初次提示、聊天室 Optimistic UI + Markdown + DEV 分流、Firefly 分頁分類/選配標籤/預設 `Cash account`，以及 L1 畫像行內編輯與刪除（UI + Agent 工具）。

### 7.3 Milestone 9 — Discord Bot 通道整合（`backend/app/channels/discord/`，本次執行）

1. **開箱即用 ＋ 延遲載入雙重防呆（方案 A）**：
   - 輕量 `discord.py>=2.4.0` 納入核心 `backend/requirements.txt`，讓標準 Docker 映像檔開箱即可啟用 Discord；重型選配（`litellm`、未來 `sqlite-vec`）留於 `requirements-optional.txt` 並以 `INSTALL_OPTIONAL=${INSTALL_OPTIONAL:-false}` 控制。
   - 程式碼內所有 `import discord` 仍維持延遲載入（lazy import）；即使在精簡未安裝環境下，主服務與全部測試依然 100% 零報錯啟動，並在狀態 API 回傳 `installed: false` 與安裝指引。
2. **同 Event Loop 非同步運行與免重啟即時開關**：
   - `DiscordBotManager` 嚴禁呼叫阻塞式 `bot.run()`，必須在 FastAPI 既有 asyncio Event Loop 中以 `asyncio.create_task(bot.start(token))` 背景啟動，並於停用開關或 FastAPI lifespan 關閉時優雅 `await bot.close()`。
   - **安全白名單（Allowlist）**：設定項 `discord_allowed_user_id`（支援單一或逗號分隔多組 User ID）。凡非白名單使用者的訊息、Slash 指令與按鈕點擊**一律拒絕／忽略**，確保私人 LLM 額度與 Firefly 帳本安全。
   - **設定頁即時開關（`DiscordChannelPanel`）**：使用者可在 `SettingsPage` 隨時開啟或關閉 Discord Bot（不須重啟後端），方便於開發機與正式容器間自由切換或暫停連線；面板內醒目提醒 **「請務必至 Discord Developer Portal 的 Bot 頁面開啟 Message Content Intent 權限」**；支援填寫 Bot Token（Fernet 加密儲存、回傳遮罩）、Allowed User ID、選填 Notify Channel ID（留空則預設 DM 白名單用戶）與選填 Chat Channel ID（留空則僅回應 DM 與 `@Bot` 提及），並附即時連線狀態燈號與「發送測試推播」鈕。
3. **自然語言對話 ＋ HITL 記帳互動按鈕**：
   - 支援在私訊（DM）、指定對話頻道或 `@Bot` 提及時直接與 W.A.S.A.T. Agent 對話（共用同套人設、L1 用戶畫像、Firefly 上下文與工具鏈，對話紀錄寫入 `channel="discord"` 會話，且回覆超過 2,000 字自動分段防報錯）。
   - 當 Agent 建立記帳草稿（`transaction_draft`）時，Bot 送出結構化 Discord **Embed**（含品項、金額、幣別、帳戶、分類、標籤與任何 `validation_warnings`），並附上兩顆互動按鈕 **`[✅ 確認入帳]`** 與 **`[❌ 取消]`**：
     - 點擊按鈕前二次檢查 `interaction.user.id` 白名單；點擊「確認入帳」直接呼叫 `finance/drafts.py` 寫入 Firefly III（同步觸發 `TransactionRecordedEvent` 推播 HoloCubic）並將按鈕改為已入帳停用狀態；若草稿含 `validation_warnings`（帳戶/幣別無效）則鎖定確認鈕，請使用者用文字指定修正。
4. **5 顆零 Token 快捷指令（Slash Commands，直連後端不呼叫 LLM）**：
   - `/summary [range: today|month] [currency]`：以 Embed 顯示今日或本月花費、剩餘預算與前 4 大分類。
   - `/habit [habit_name] [count]`：留空則列出今日習慣進度；填入名稱則直接打卡並回傳連續天數（Streak）且觸發 Cubic 開心回饋。
   - `/today`：以 Embed 列出今日行程、待辦與尚未打卡的習慣。
   - `/pomo [action: start|pause|resume|stop|status] [task] [minutes]`：直接控制番茄鐘並同步至 HoloCubic。
   - `/new`：結束目前 Discord 對話串、開新對話（100% 保留 L1 記憶）。
   - *(啟動 `on_ready` 時同步全域指令，並同步複製至已加入之個人伺服器以實現秒級生效，無須苦等 1 小時快取。)*
5. **人設主動陪伴推播（EventBus 解耦）**：
   - `DiscordBotManager` 訂閱 `ProactiveMessageEvent`：當 M8 主動陪伴規則觸發且 Discord Bot 正在運行時，自動將人設問候訊息推播至 `discord_notify_channel_id`（若未設定則私訊 DM `discord_allowed_user_id`），並可在 Discord 直接回覆該訊息繼續對話轉排程或打卡。

### 7.4 Milestone 10–12 — Google 同步、月報／選配日記／`sqlite-vec`（後續排程）

- **Google Calendar & Tasks（`backend/app/integrations/google/`，M10 單向 / M12 雙向）**：新增 `external_sync_links` 映射表，於 `core/events.py` 補發 `ScheduleChangedEvent` / `ScheduleDeletedEvent`，純 `httpx` 呼叫 Google API，OAuth Token 複用 `app_settings` Fernet 加密（開發期以測試帳號 7 天模式驗證，上線接真實資料再切 Production）。
- **月度自動總結報表、選配日記模組與 `sqlite-vec` 記憶（M11）**：
  - `backend/app/reports/`：彙整 Firefly 收支、時間線專注時數、習慣達成率與（選配）日記摘要生成週/月報。
  - `backend/app/diary/`（選配，可於設定頁 `feature_diary_enabled` 開關）：新增 `diary_entries` 表，提供輕量日記撰寫與 Agent `write_diary` / `search_diary` 工具。
  - `sqlite-vec`：以延遲載入方式提供可開關的語意向量檢索。