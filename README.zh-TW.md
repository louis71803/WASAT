[English](README.md) | [繁體中文](README.zh-TW.md)

# W.A.S.A.T.

**W**orkflow, **A**ccounting, **S**chedule & **A**mbient **T**erminal

一套開源、可完全自架、模組化的個人生活 AI 夥伴平台：將零侵入複式記帳（[Firefly III](https://github.com/firefly-iii/firefly-iii)）、跨時區排程與習慣追蹤、具活人感的五層記憶進化引擎、20-20-20 護眼與久坐微休息，以及事件驅動桌面終端整合於一身——並內建網頁虛擬模擬器，**無需實體硬體即可零門檻上手**。

> **目前版本（`v0.10.1`）：** Phase 1（MVP）、Phase 2A（習慣熱力圖、主動陪伴、Discord Bot、Google 雙向同步、日記、月報與 L2 混合語意記憶）及 Phase 2.5（通道解耦、五層記憶與夜間做夢、兩階段安全遺忘、宿主機在席偵測與 20-20-20 微休息陪做）均已完成落地。

---

## 核心亮點

- **零侵入 Firefly III 多幣別與 HITL 兩階段確認記帳**
  - 嚴格多幣別隔離統計（`TWD`、`USD`、`EUR` 等絕不混加），支援帳戶原生幣別自動繼承與幣別後綴正規化。
  - **HITL 兩階段確認：** 對話提及支出、收入或轉帳時先產生可編輯記帳草稿卡（支援分類與標籤），經您確認後才寫入帳本，並提供近期錯帳一鍵刪除。
- **雙軌 LLM 供應商管理與選配語意記憶**
  - 支援多組命名供應商切換（OpenAI 相容端點、本機 **Ollama**、**LiteLLM Proxy** 皆支援本機免 Key 放行），選配原生 `litellm` 與輕量**背景 Worker 模型**（專責主動提醒、月報、日記批註與夜間做夢）。
  - 選配 **L2 Hybrid 語意向量記憶**：結合 SQLite FTS5 與 OpenAI 相容 `/embeddings`（支援 `sqlite-vec` 加速或零依賴純 Python 餘弦備援），提供 RRF 混合排序與可開關 Top-K 自動語意召回。
- **活人感五層記憶與進化引擎**
  - **Web / Discord 共享每日主串與跨日不斷片：** 以當地 `04:00` 為邏輯換日線（附 2 小時靜置保護與昨日前情自動銜接），搭配程式碼區塊安全的分段活人氣泡輸出。
  - **獨立通知中心與情境靜默守衛：** 主動關懷、到點提醒與微休息紀錄獨立管理（附 30 天履約統計），結合零 Token 外出／桌前行程靜默判斷，不污染日常對話歷史。
  - **自動每日日誌、獨立頁邊批註與夜間 L4 做夢覆盤：** 靜默彙整每日日誌、提供不改寫原文的人設頁邊批註、收集 Discord Emoji Reaction 隱式反饋，並在夜間自動整理事實、人物關係與相處策略。
  - **兩階段安全遺忘與不可逆雜湊墓碑：** 先唯讀盤點並取得明確確認 → 鎖定執行精準清理 → 寫入不可逆 SHA-256 墓碑，徹底杜絕已遺忘記憶被夜間做夢重新寫回。
- **跨時區排程、番茄鐘、彈性習慣熱力圖、月報與 Google 雙向同步**
  - 內建 APScheduler 跨時區日／週／月時間線、UTC 牆鐘番茄鐘、每日／ISO 每週彈性習慣熱力圖、每月自動人設總結報表，以及純 `httpx` 的 **Google Calendar & Tasks** 雙向增量同步（`syncToken` / `updatedMin` ＋ 零迴圈保護）。
- **宿主機在席偵測、20-20-20 微休息與五態虛擬 HoloCubic**
  - 零外部依賴的宿主機在席代理（`tools/presence_agent.py`，隱私優先：僅讀系統閒置秒數與是否全螢幕），搭配瀏覽器自動備援與健康優先的 20-20-20 護眼／每小時伸展引擎。
  - 內建 **68×46 mm 網頁虛擬 HoloCubic 模擬器**，與未來實體硬體 100% 共用 `/ws/cubic` 五態協議（`IDLE`、`FINANCE_POPUP`、`POMODORO`、`AGENT_NOTIFY`、`BREAK_COMPANION`）。

---

## 極簡系統架構圖

```text
[網頁控制中心 / 通知 / 虛擬終端]   [tools/presence_agent.py]  [Discord Bot]  [Google APIs]  [(P2B) 實體終端]
        │ REST / SSE / WS              │ 本機 15s 心跳         │ #chat/#notify   ▲ ▼ REST       │ LAN WS
========▼==============================▼=======================▼=================│=│============▼============
                            W.A.S.A.T. 模組化單體後端 (FastAPI + SQLite WAL)
   ┌──────────────────┐   ┌────────────────────┐   ┌───────────────────┐   ┌─────────────────────────────┐
   │  agent/ & llm/   │   │ scheduler/ habits/ │   │     finance/      │   │        presence/            │
   │  五層記憶進化     │──►│ diary/ notif/      │   │ Firefly 適配器     │   │ 宿主機在席 + 20-20-20       │
   │  兩階段安全遺忘   │   │ 番茄鐘 + FTS5       │   │ (REST v1 + HITL)  │   │ 微休息引擎                   │
   └────────┬─────────┘   └─────────┬──────────┘   └─────────┬─────────┘   └──────────────┬──────────────┘
            │                       └────────────┬───────────┴────────────────────────────┘
            ▼                                    ▼
   [單一 SQLite WAL + FTS5]           [core/events.py (Async EventBus)]
                                        ├──► cubic_gateway/ (五態 /ws/cubic 閘道)
                                        ├──► proactive/ · reports/ · memory_consolidation/ (L4 做夢)
                                        ├──► channels/discord/ (#notify, #chat, 6 斜線指令, Reaction)
                                        └──► integrations/google/ (EventBus 即時推送 + 增量拉取)
```

完整資料表欄位、模組依賴矩陣、REST API 與 `/ws/cubic` 協議硬上限請參閱 [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md)。

---

## 快速啟動（Quick Start）

### 方式一：Production Docker 一鍵部署（推薦）

前置需求：**Git**、**Docker** 與 **Docker Compose**。

```bash
git clone https://github.com/louis71803/WASAT.git
cd WASAT
cp infra/.env.example .env
```

- **直連既有 Firefly III / 本機 LLM（預設模式）：**
  於 `.env` 設定 `FIREFLY_BASE_URL=http://host.docker.internal:<your-firefly-port>`（以及選配本機 LLM 如 `http://host.docker.internal:11434/v1`），接著啟動：
  ```bash
  docker compose -f infra/docker-compose.yml up -d
  ```
- **從零一鍵全裝（內含 Firefly III + MariaDB）：**
  於 `.env` 設定 `FIREFLY_BASE_URL=http://firefly-core:8080`，接著執行：
  ```bash
  docker compose -f infra/docker-compose.yml --profile with-firefly up -d
  ```
- **選配重型加速套件（`litellm` / `sqlite-vec`）：**
  預設映像檔維持輕量開箱即用（已內建 `discord.py` 與純 Python 餘弦向量檢索）。若需原生 `litellm` 或 `sqlite-vec`，請於 `.env` 設定 `INSTALL_OPTIONAL=true` 後重建：
  ```bash
  docker compose -f infra/docker-compose.yml up -d --build
  ```

啟動完成後打開 **`http://localhost:3000`** 即可於 **設定（Settings）** 完成初始化，所有資料持久化於 `./data/wasat.db`。

### 方式二：本地開發模式（開發者／貢獻者）

前置需求：**Conda**（或 Python 3.11+ 與 Node.js 20+ / `pnpm`），以及執行隔離 Firefly III 開發沙盒（Port `18080`，絕不碰真實帳本）所需的 **Docker Desktop**。

```bash
# 1. 建立 Conda 環境並複製環境變數範本
conda env create -f environment.yml
conda activate wasat
cp infra/.env.example .env

# 2. 啟動隔離開發用 Firefly III 沙盒（http://localhost:18080）
docker compose -f infra/docker-compose.dev.yml up -d

# 3. 終端機 1 — 啟動 FastAPI 後端（http://localhost:8000，API 文件於 /docs）
uvicorn app.main:app --app-dir backend --reload --port 8000

# 4. 終端機 2 — 啟動 Vite + React 前端（http://localhost:5173）
cd frontend && pnpm install && pnpm dev
```

執行靜態檢查與自動化測試（全數採離線 Mock，絕不發送真實外部請求）：

```bash
ruff check backend
pytest backend/tests
cd frontend && pnpm exec tsc --noEmit && pnpm build
```

---

## 設定指引導覽表（Setup Guides Hub）

為保持首頁精簡好讀，各整合模組的完整圖文步驟均收錄於 `docs/guides/zh-TW/`：

| 主題 | 設定指南 | 內容摘要 |
| :--- | :--- | :--- |
| **Firefly III 記帳** | [Firefly III 整合指南](docs/guides/zh-TW/firefly-setup.md) | 直連既有帳本 vs. `--profile with-firefly` vs. `18080` 開發沙盒、建立 PAT、多幣別隔離與 HITL 安全邊界。 |
| **Discord Bot** | [Discord Bot 整合指南](docs/guides/zh-TW/discord-setup.md) | 關閉 Public Bot、開啟 Message Content Intent、安全白名單、`#notify`/`#chat` 分流與 6 顆零 Token 斜線指令。 |
| **Google 雙向同步** | [Google OAuth 整合指南](docs/guides/zh-TW/google-oauth-setup.md) | 啟用 Calendar/Tasks API、3 組 Redirect URI、雙向增量同步（`syncToken`/`updatedMin`）與切換 Production 防 7 天過期。 |
| **在席與 20-20-20 微休息** | [宿主機在席與微休息指引](docs/guides/zh-TW/presence-setup.md) | 透明隱私聲明、`tools/presence_agent.py`（Windows 實機支援＋macOS/Linux 備援）、20-20-20 節奏與 `BREAK_COMPANION`。 |
| **系統架構與開發文件** | [系統架構設計書 (`v2.7`)](docs/ARCHITECTURE.md) · [開發環境指南](docs/DEV_SETUP_GUIDE.md) | 完整模組依賴矩陣、SQLite Schema、REST 契約、`/ws/cubic` 五態協議與 Windows/Docker 開發流程。 |

---

## 開發路線圖（Roadmap）

- [x] **Phase 1 MVP（`v0.1.0` – `v0.1.1`）：** FastAPI + SQLite WAL/FTS5 核心、Firefly III 多幣別與 HITL 記帳、雙軌 LLM Agent、跨時區排程與番茄鐘、React 控制中心、四態虛擬模擬器與正式 Docker Compose 打包。
- [x] **Phase 2A（`v0.2.0` – `v0.7.0`）：** 每日與 ISO 每週彈性習慣熱力圖、主動陪伴、Discord Bot（6 顆零 Token 指令與 HITL 按鈕）、Google Calendar & Tasks 雙向增量同步、內建日記、月度自動總結報表，以及選配 L2 混合語意向量記憶（`sqlite-vec` / Python 餘弦）。
- [x] **Phase 2.5（`v0.8.0` – `v0.10.1`）：** 獨立通知中心與履約統計、Discord `#notify`/`#chat` 分流、活人氣泡、Web/Discord 共享每日主串、五層記憶與夜間 L4 做夢、日記頁邊批註、兩階段安全遺忘與不可逆雜湊墓碑、零依賴宿主機在席代理（雙槽位防覆寫與即時倒數）、20-20-20 微休息引擎，以及 HoloCubic 第五態（`BREAK_COMPANION`）。
- [ ] **多模態圖片／PDF 與選配 Decision 閘門：** Web／Discord 上傳圖片與 PDF（發票收據記帳、海報／課表排程、文件問答）以及選配前置決策閘門。
- [ ] **前端多語系 i18n（`v1.0.0`）：** 待核心介面定型後導入 `react-i18next` 完整多語系切換。
- [ ] **Phase 2B（實體硬體上線）：** 實體 HoloCubic Lua + LVGL 應用程式（`holocubic/`），共用 `/ws/cubic` 協議並支援區網一鍵部署。
- [ ] **Phase 3（語音與桌面陪伴）：** Push-to-Talk 語音輸入（`i2s` → STT）、像素桌寵精靈包與環境互動視覺。

---

## 開源致謝與靈感來源（Acknowledgements & Inspirations）

W.A.S.A.T. 是以 FastAPI ＋ 單一 SQLite WAL 架構從零獨立開發的開源專案，謹向以下優秀開源專案致謝：

- **[Firefly III](https://github.com/firefly-iii/firefly-iii)**：成熟的開源複式記帳核心，W.A.S.A.T. 以零侵入方式透過官方 REST API v1 整合。
- **[G4W (MoFrom-FG/G4W)](https://github.com/MoFrom-FG/G4W)**：感謝原作者在個人生活 Agent 循環、主動陪伴反思、L4 長期記憶壓縮（做夢覆盤）與時間線概念上的重要啟發；W.A.S.A.T. 在此基礎上以 FastAPI ＋ 單一 SQLite WAL 架構從零獨立重構。
- **[Stretchly](https://github.com/hovancik/stretchly)**：感謝這個優秀的開源休息提醒軟體（BSD-2-Clause），啟發了 W.A.S.A.T. 的 20-20-20 護眼微休息、每小時伸展長休息節奏與健康提醒設計。
- **[HoloCubic Apps](https://github.com/clocteck/holocubic-apps)**：提供 68×46 mm 桌面終端顯示規格與 Lua + LVGL 生態參考，奠定 `/ws/cubic` 軟硬共用協議基礎。

---

## 授權條款（License）

本專案採用 **MIT License** 釋出，詳見 [LICENSE](LICENSE)。
