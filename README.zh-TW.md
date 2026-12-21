[English](README.md) | [繁體中文](README.zh-TW.md)

# W.A.S.A.T. `v0.13.1`

**W**orkflow, **A**ccounting, **S**chedule & **A**mbient **T**erminal

一套開源、可完全自架、模組化的個人生活 AI 夥伴平台：將零侵入複式記帳（[Firefly III](https://github.com/firefly-iii/firefly-iii)）、多模態圖片與 PDF 閱讀、統一五角色 AI 模型中心與選配決策閘門、具活人感的五層記憶進化引擎、跨時區排程與習慣、20-20-20 護眼微休息，以及事件驅動桌面終端整合於一身——並內建網頁虛擬模擬器，**無需實體硬體即可零門檻上手**。

> **目前版本（`v0.13.1`）：** Phase 1（MVP）、Phase 2A、Phase 2.5 與 Phase 2.6（統一五角色模型中心、多模態圖片／PDF 閱讀、雙協議選配 Decision 決策閘門）已 100% 完工，**144/144 項自動化測試全數通過**。

---

## 核心亮點

- **零侵入複式記帳（Firefly III）**
  - 嚴格多幣別隔離（`TWD`、`USD`、`EUR` 等絕不混加）、帳戶原生幣別繼承與後綴防錯正規化、轉帳、**HITL 兩階段確認記帳卡**、一鍵刪錯帳，以及已入帳交易事後修改標籤與欄位。
- **統一五角色 AI 模型中心 & 選配 Decision 決策閘門**
  - 單一供應商連線池（OpenAI 相容、Gemini 相容、本機 Ollama 免 Key、LiteLLM Proxy）集中分派 `Chat / Worker / Embedding / Vision / Decision` 五個角色並支援各別一鍵實測。
  - 選配三道低延遲決策閘門：**9 域工具分流**（純閒聊省 **>93%** 工具 Token）＋ 條件式 L2 記憶召回 ＋ 即時讀空氣（Gate 1）、安全遺忘客觀確認鎖（Gate 2）、零阻塞語意桌前靜默快取（Gate 3）；自動適配原生 **System One（`/v1/systemone`）** 與 **OpenAI Chat JSON** 雙協議且嚴格 **Fail-Open**。
- **多模態圖片與 PDF 閱讀（Web ＋ Discord）**
  - 支援拍照、拖曳、`Ctrl+V` 貼圖與 Discord `#chat` 直接傳檔（免打字）；瀏覽器端 **`pdf-lib`** 自動將大型 PDF 拆批為每批 10 頁分讀。
  - 採用**方案 C 黃金混合**視覺橋接（`Vision` 產出結構化摘錄與 6 類標準檔案分類 → `Chat` 執行人設回覆與工具）、**30 天未釘選原檔自動清理**（永久保留可檢索文字摘錄）、**`📌` 永久釘選保護**與月報主動詢問。
- **活人感五層記憶、夜間做夢與安全遺忘**
  - Web / Discord 共享每日主串與跨日不斷片（`04:00` 換日線＋2 小時靜置保護）、分段活人氣泡、**`#notify` 單行通知 Emoji 直接核銷**與獨立通知中心（30 天履約統計）。
  - 手寫日記與獨立人設頁邊批註（自動日誌可選配）、Discord Reaction 隱式反饋、**L4 夜間做夢覆盤**與一鍵安全去重整理、選配 **L2 Hybrid 語意記憶**（`sqlite-vec`／純 Python 餘弦），以及**兩階段安全遺忘管線**與不可逆 SHA-256 雜湊墓碑。
- **時間管理、習慣與健康守護**
  - 跨時區 APScheduler 排程與 UTC 牆鐘番茄鐘、**Google Calendar & Tasks** 雙向增量同步（`syncToken`／`updatedMin`）、每日／ISO 每週彈性習慣熱力圖、月度自動總結報表、隱私優先宿主機在席偵測 ＋ **20-20-20 微休息引擎**，以及與未來實體 HoloCubic 100% 共用 `/ws/cubic` 五態協議（`IDLE`、`FINANCE_POPUP`、`POMODORO`、`AGENT_NOTIFY`、`BREAK_COMPANION`）之 **68×46 mm 網頁虛擬模擬器**。

---

## 極簡系統架構圖

```text
[網頁端 / pdf-lib / 虛擬終端]       [tools/presence_agent.py]  [Discord 圖/PDF]   [Google APIs]  [(P2B) 實體終端]
        │ REST / SSE / WS                │ 本機 15s 心跳         │ #chat / #notify    ▲ ▼ REST       │ LAN WS
========▼================================▼=======================▼====================│=│============▼============
                              W.A.S.A.T. 模組化單體後端 (FastAPI + SQLite WAL)
   ┌───────────────────┐   ┌────────────────────┐   ┌───────────────────┐   ┌─────────────────────────────┐
   │      agent/       │   │ scheduler/ habits/ │   │     finance/      │   │        presence/            │
   │ VisionBridge      │──►│ diary/ notif/      │   │ Firefly 適配器     │   │ 雙槽位在席心跳 +             │
   │ ToolSelector (9域)│   │ 番茄鐘 + FTS5       │   │ (REST v1 + HITL)  │   │ 20-20-20 引擎 + O(1) 快取   │
   └────┬─────────┬────┘   └─────────┬──────────┘   └─────────┬─────────┘   └──────────────┬──────────────┘
        │         ▼                  │                        │                            │
        │  ┌──────────────┐          └────────────────────────┴────────────────────────────┘
        │  │  decision/   │                                   ▼
        │  │  Gate 1 / 2  │                 [core/ (Async EventBus + ScheduleVerdictCache)]
        │  │  & Gate 3    │                   ├──► cubic_gateway/ (五態 /ws/cubic 閘道)
        ▼  └──────┬───────┘                   ├──► proactive/ · reports/ · memory_consolidation/ (L4 做夢)
   ┌──────────────▼───────┐                   ├──► channels/discord/ (#notify Emoji 核銷, #chat 附件, 6 指令)
   │  llm/ (五角色中心)    │                   └──► integrations/google/ (EventBus 即時推送 + 增量拉取)
   │  Chat/Worker/Embed/  │
   │  Vision/Decision     │───► [單一 SQLite WAL + FTS5 + data/attachments/YYYY-MM/]
   └──────────────────────┘
```

完整資料表 Schema、嚴格模組依賴矩陣、REST 契約與 `/ws/cubic` 五態協議硬上限請參閱 [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md)。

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
  於 `.env` 設定 `FIREFLY_BASE_URL=http://host.docker.internal:<your-firefly-port>`（及選配本機 LLM 如 `http://host.docker.internal:11434/v1` 或 `http://host.docker.internal:4000/v1`），接著啟動：
  ```bash
  docker compose -f infra/docker-compose.yml up -d
  ```
- **從零一鍵全裝（內含 Firefly III + MariaDB）：**
  於 `.env` 設定 `FIREFLY_BASE_URL=http://firefly-core:8080`，接著執行：
  ```bash
  docker compose -f infra/docker-compose.yml --profile with-firefly up -d
  ```
- **選配重型加速套件（`litellm` / `sqlite-vec`）：**
  預設映像檔維持輕量開箱即用（已內建 `discord.py`、`Pillow`、`pypdf` 與純 Python 餘弦檢索）。若需原生 `litellm` 與 `sqlite-vec`，請於 `.env` 設 `INSTALL_OPTIONAL=true` 後重建：
  ```bash
  docker compose -f infra/docker-compose.yml up -d --build
  ```

啟動後開啟 **`http://localhost:3000`** 即可於 **設定（Settings）** 完成初始化，持久化資料存於 `./data/wasat.db` 與 `./data/attachments/`。

### 方式二：本地開發模式（開發者／貢獻者）

前置需求：**Conda**（或 Python 3.11+ 與 Node.js 20+ / `pnpm`）及 **Docker Desktop**（用於 Port `18080` 隔離 Firefly III 開發沙盒，絕不碰真實帳本）。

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

執行靜態檢查與自動化測試（全數離線 Mock，零外部請求）：

```bash
ruff check backend
pytest backend/tests
cd frontend && pnpm exec tsc --noEmit && pnpm build
```

---

## 設定指引導覽表（Setup Guides Hub）

為保持首頁精簡好讀，各整合模組的完整設定步驟均收錄於 `docs/guides/zh-TW/`：

| 主題 | 設定指南 | 內容摘要 |
| :--- | :--- | :--- |
| **AI 模型與 Decision 閘門** | [AI 模型中心與 Decision 指南](docs/guides/zh-TW/ai-models-setup.md) | 單一供應商連線池、五角色分配中心（`Chat`/`Worker`/`Embedding`/`Vision`/`Decision`）、L2 語意記憶、多模態與雙協議 Decision 閘門。 |
| **Firefly III 記帳** | [Firefly III 整合指南](docs/guides/zh-TW/firefly-setup.md) | 直連既有帳本 vs. `--profile with-firefly` vs. `18080` 開發沙盒、建立 PAT、多幣別隔離、HITL 草稿與事後修改交易。 |
| **Discord Bot** | [Discord Bot 整合指南](docs/guides/zh-TW/discord-setup.md) | 關閉 Public Bot、開啟 Message Content Intent、安全白名單、`#notify` 單行 Emoji 核銷、`#chat` 圖片／PDF 上傳與 6 顆零 Token 指令。 |
| **Google 雙向同步** | [Google OAuth 整合指南](docs/guides/zh-TW/google-oauth-setup.md) | 啟用 Calendar/Tasks API、3 組 Redirect URI、切換 Production 防 7 天過期、雙向增量同步與 Agent 全控排程任務。 |
| **在席與 20-20-20 微休息** | [宿主機在席與微休息指引](docs/guides/zh-TW/presence-setup.md) | 透明隱私聲明、`tools/presence_agent.py`（Windows 實機支援＋macOS/Linux 備援）、20-20-20 節奏、桌前提醒聯動與 `BREAK_COMPANION`。 |
| **系統架構與開發文件** | [系統架構設計書 (`v2.10`)](docs/ARCHITECTURE.md) · [開發環境指南](docs/DEV_SETUP_GUIDE.md) | 完整模組依賴矩陣、SQLite Schema、REST 契約、`/ws/cubic` 五態協議與 Windows/Docker 開發流程。 |

---

## 開發路線圖（Roadmap）

- [x] **Phase 1 MVP（`v0.1.0` – `v0.1.1`）：** FastAPI + SQLite WAL/FTS5 核心、Firefly III 多幣別與 HITL 記帳、雙軌 LLM Agent、跨時區排程與番茄鐘、React 控制中心、虛擬模擬器與正式 Docker Compose。
- [x] **Phase 2A（`v0.2.0` – `v0.7.0`）：** 每日與 ISO 每週彈性習慣熱力圖、主動陪伴、Discord Bot（6 顆零 Token 指令與 HITL 按鈕）、Google Calendar & Tasks 雙向增量同步、內建日記、月度自動總結報表，以及選配 L2 混合語意向量記憶。
- [x] **Phase 2.5（`v0.8.0` – `v0.11.1`）：** 獨立通知中心、Discord `#notify`/`#chat` 分流與單行 Emoji 核銷、活人氣泡、共享每日主串、五層記憶與夜間 L4 做夢＋一鍵安全去重整理、兩階段安全遺忘與 SHA-256 墓碑、宿主機在席代理、20-20-20 微休息引擎、HoloCubic 第五態（`BREAK_COMPANION`）、已入帳交易事後修改，以及統一五角色 AI 模型路由中心。
- [x] **Phase 2.6（`v0.12.0` – `v0.13.1`，144/144 項自動化測試通過）：** 多模態圖片與大型 PDF 拆批閱讀（Web ＋ Discord、方案 C 視覺橋接、6 類標準分類、30 天清理＋`📌` 釘選保護）及雙協議選配 Decision 決策閘門（`auto`／原生 **System One** `/v1/systemone`／**OpenAI Chat JSON**、Gate 1/2/3 與 Fail-Open）。
- [ ] **M15 — 前端整體介面樣貌重塑（UI / UX Redesign）：** 全面升級設計系統、頁面佈局、附件庫檢視與深淺色互動體驗。
- [ ] **M16 — 前端多語系 `react-i18next` 與 `v1.0.0` 正式發版：** 待 M15 介面定型後一次抽離完整雙語語料（`zh-TW`／`en`）並釋出開源 `v1.0.0`。
- [ ] **Phase 2B（實體硬體上線）：** 實體 HoloCubic Lua + LVGL 應用程式（`holocubic/`），共用 `/ws/cubic` 五態協議並支援區網一鍵部署。
- [ ] **Phase 3（語音輸入與像素桌寵）：** Push-to-Talk 語音輸入（`i2s` → STT）、像素桌寵精靈包與桌面環境視覺。

---

## 開源致謝與靈感來源（Acknowledgements & Inspirations）

W.A.S.A.T. 是以 FastAPI ＋ 單一 SQLite WAL 架構從零獨立開發的開源專案，謹向以下優秀開源專案致謝：

- **[Firefly III](https://github.com/firefly-iii/firefly-iii)**：成熟的開源複式記帳核心，W.A.S.A.T. 透過官方 REST API v1 零侵入整合。
- **[G4W (MoFrom-FG/G4W)](https://github.com/MoFrom-FG/G4W)**：感謝原作者在個人生活 Agent 循環、主動陪伴反思、L4 長期記憶壓縮（做夢覆盤）與時間線概念上的重要啟發；W.A.S.A.T. 在此基礎上以 FastAPI ＋ 單一 SQLite WAL 架構獨立重構。
- **[Stretchly](https://github.com/hovancik/stretchly)**：感謝這個優秀的開源休息提醒軟體（BSD-2-Clause），啟發了 W.A.S.A.T. 的 20-20-20 護眼微休息、每小時伸展長休息節奏與健康提醒設計。
- **[HoloCubic Apps](https://github.com/clocteck/holocubic-apps)**：提供 68×46mm 桌面終端顯示規格與 Lua + LVGL 生態參考，奠定 `/ws/cubic` 軟硬共用五態協議基礎。

---

## 授權條款（License）

本專案採用 **MIT License** 釋出，詳見 [LICENSE](LICENSE)。
