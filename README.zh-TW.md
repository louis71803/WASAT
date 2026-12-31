<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/guides/images/wasat-banner-dark.png" />
    <source media="(prefers-color-scheme: light)" srcset="docs/guides/images/wasat-banner-light.png" />
    <img src="docs/guides/images/wasat-banner-light.png" width="420" alt="W.A.S.A.T." />
  </picture>
</p>

[English](README.md) | [繁體中文](README.zh-TW.md)

# W.A.S.A.T.

**W**orkflow, **A**ccounting, **S**chedule & **A**mbient **T**erminal

![License: MIT](https://img.shields.io/badge/License-MIT-D97757?style=flat-square)
![Version: v0.22.1](https://img.shields.io/badge/Version-v0.22.1-4F8A6E?style=flat-square)
![Backend: FastAPI | Python 3.11](https://img.shields.io/badge/Backend-FastAPI%20%7C%20Python%203.11-3776AB?style=flat-square)
![Frontend: React 18 | TypeScript](https://img.shields.io/badge/Frontend-React%2018%20%7C%20TypeScript-3178C6?style=flat-square)
![2.5D Avatar: zeikar/iki (WebGL2)](https://img.shields.io/badge/2.5D%20Avatar-zeikar%2Fiki%20(WebGL2)-B45309?style=flat-square)

一套開源、可完全自架、具溫度的個人生活 AI 夥伴平台：將 2.5D 即時互動角色（[zeikar/iki](https://github.com/zeikar/iki)）、多人格分層記憶、零侵入複式記帳（[Firefly III](https://github.com/firefly-iii/firefly-iii)）、跨時區排程與習慣、安全連網感知與自適應貼圖、20-20-20 護眼微休息，以及事件驅動桌面終端整合於一身——**無需實體硬體即可零門檻上手**。

<!-- 📸 TODO Screenshot (Hero): ![W.A.S.A.T. 暖陽書房總覽與 2.5D 互動夥伴](docs/guides/images/readme-hero-dashboard.png) -->

---

## 核心亮點（`v0.22.1`）

### 1. 暖陽書房介面、官方品牌識別、邊框像素小精靈與 2.5D 互動夥伴
- **暖陽書房 / 暖炭咖啡雙主題與官方品牌視覺：** 純 MIT `<canvas>` 水彩互動圓點波背景、無界可收合側邊欄與真實 History API 網址路由（`/` · `/timeline` · `/timeline/reports` · `/habits` · `/agent` · `/agent/diary` · `/settings`）、L8 摺紙雙翼方徽＋M2 全鏡像字標、單屏 Bento 財務總覽（每日折線／累計預算／分類橫柱三視圖＋點框彈窗編輯），以及極簡對話與手寫日記工作區。
- **WebGL2 單實例浮動 2.5D 頭像（`zeikar/iki`）：** 圓形夥伴頭像於側邊欄與聊天室／日記頁邊平滑飛移，附帶頭像外緣極細番茄鐘進度環、滑鼠視線追蹤與戳臉互動彩蛋。
- **多軌道像素小精靈（Mascot）：** 輕量 `16×16` 銳利 SVG 像素夥伴於側邊欄、2.5D 頭像與引導／示範卡頂緣巡邏，支援拋物線跨軌跳躍、滑鼠微互動、待機打盹，以及記帳／習慣打卡慶祝連動（可於系統設定自由開關）。
- **官方開源雙胞胎 Castor & Pollux：** 內建 26/28 組細緻表情，透過獨立 `assets-twins-v1` Release 一鍵腳本下載（`scripts/download-official-avatars.bat`／`tools/download_official_avatars.py`），與個人自訂 `custom/` 資料夾徹底隔離。

<!-- 📸 TODO Screenshot: ![官方開源雙胞胎 Castor 與 Pollux 展示](docs/guides/images/twins-showcase.png) -->
<!-- 📸 TODO Screenshot: ![W.A.S.A.T. 極簡對話工作區與 2.5D 互動頭像](docs/guides/images/readme-chat-25d-avatar.png) -->

### 2. 多人格記憶分層與擬人化互動（Multi-Persona & Humanized Companion）
- **單一 SQLite 零拆庫雙層架構：** **層 A 共用**客觀生活紀錄（記帳、排程、L1 主題分組畫像、L3 週節奏生活簡報、人物、日記、Open-Loop 惦記事項）＋ **層 B 按人格隔離**（獨立今日主串、專屬相處策略、Reaction 訊號、`.iki` 外觀綁定、L4 雙軌做夢與跨人格交接防串味）。
- **真人對話節奏：** 工具回執膠囊、安全分段逐氣泡浮現、Web（仿 Discord 浮動工具條）與 Discord 雙端引用回覆、Discord 連發防抖合併與 `react_only` 純表情輕互動、三階動態取樣（`0.45 / 0.75 / 0.95`）與參數級 400 快取。
- **活人生命感：** Open-Loop 智慧空檔自然關心（綜合日曆、滑鼠停頓與番茄鐘空檔，拒絕鬧鐘式打擾）、Gate 4 表情餘韻與戳臉記憶，以及 0-Token 輕量世界觀 Lorebook。

### 3. 安全連網感知與自適應貼圖／梗圖（Safe Web Radar & Adaptive Stickers）
- **三層零門檻連網搜尋 ＋ 三層反向防火牆：** 支援 Lv.0 免 Key 免費標準 RSS、Lv.1 Tavily / Brave 全網與社群索引、Lv.2 自訂 RSS（相容自架 RSSHub / SearXNG）。強制套用 HTML 隱藏字消毒＋隨機 Nonce 沙盒、**讀網頁同輪硬鎖 18 項寫入工具**（外部網頁絕無法碰觸帳本與日曆）與 SSRF / URL 外洩白名單。
- **動態去個資興趣雷達：** 隨對話自然累積抽象興趣分數，通過 `>= 8/10` 編輯室守衛才於空檔分享單則新鮮事，並具備 30 天回饋降溫閉環。
- **自適應貼圖與梗圖互動：** 自動辨識收錄聊天傳送的 `meme_sticker`（零審查保留原味）、`official / custom / collected` 三軌隔離、選配 GIPHY / Klipy（三段分級自控）、EMA 自適應鬥圖頻率，並支援 Discord 原生貼圖與內建 GIF 視覺辨識。

<!-- 📸 TODO Screenshot: ![W.A.S.A.T. Discord 機器人對話、貼圖與單行 Emoji 核銷](docs/guides/images/readme-discord-bot.png) -->

### 4. 生活核心、熱備份、新手互動示範與統一五角色 AI 中心
- **Firefly III 零侵入多幣別複式記帳：** 嚴格按幣別統計、HITL 兩步驟確認、事後修改已入帳交易標籤／欄位與一鍵刪錯帳。
- **排程、習慣、在席健康與五態 HoloCubic：** 跨時區排程與番茄鐘、時間線與待辦點框即編輯、零成本智慧行程分類（含分類圖表事件明細 Tooltip）、**Google Calendar & Tasks** 雙向增量同步（與通知核銷聯動）、每日／ISO 每週習慣熱力圖、零依賴宿主機在席偵測（`tools/presence_agent.py`）＋ **20-20-20 護眼微休息**，以及與未來實體硬體共用 `/ws/cubic` 五態協議（`IDLE` / `FINANCE_POPUP` / `POMODORO` / `AGENT_NOTIFY` / `BREAK_COMPANION`）之 68×46 mm 網頁模擬器。
- **SQLite WAL 熱備份與安全還原：** 線上無鎖熱備份（`sqlite3.backup()`），支援可選機密脫敏、SHA-256 Zip 匯出、每日 04:15 自動保留 7 份快照，以及多重防護還原（Zip-Slip 檢查、完整性驗證、還原前自動備份與 Fernet 金鑰相容確認）。
- **聚光燈新手引導與四幕零寫入互動沙盒示範：** 單一 SVG `<mask>` 圓角挖空暗幕、真磨砂引導卡與雙模捲動鎖定，搭配零寫入跨頁互動示範（對話與工具回執 → 習慣打卡與熱力圖 → 番茄鐘綠環倒數 → 三拍無痕清空並交棒至設定頁）及小精靈拋物線跳躍；可隨時於 **系統設定** 一鍵重播（詳見 [`docs/ONBOARDING_AND_DEMO_GUIDE.md`](docs/ONBOARDING_AND_DEMO_GUIDE.md)）。
- **統一供應商連線池 ＋ 五角色模型分配：** 單一連線池（OpenAI / Gemini 相容 / 本機 Ollama 免 Key / LiteLLM Proxy）集中分派 `Chat / Worker / Embedding / Vision / Decision`，支援單輪 **10 檔圖片／PDF 混傳**與瀏覽器端 `pdf-lib` 大檔拆批、夥伴主動回傳附件，以及原生 **System One (`/v1/systemone`)** / **OpenAI Chat JSON** 雙協議 10 域智慧分流（Gate 1–4，嚴格 Fail-Open）。

<!-- 📸 TODO Screenshot: ![W.A.S.A.T. 系統設定與五角色 AI 模型中心](docs/guides/images/readme-settings-model-hub.png) -->

---

## 快速啟動（Quick Start）

### 方式一：Windows 一鍵啟動（Windows 使用者最推薦）

請先確認 **Docker Desktop** 已啟動（若已安裝 Python 3.11+ 會一併背景靜默啟動在席偵測代理）：

```powershell
git clone https://github.com/louis71803/WASAT.git
cd WASAT
copy infra\.env.example .env

# （選配）一鍵下載官方 2.5D 雙胞胎模型（Castor & Pollux，assets-twins-v1）
scripts\download-official-avatars.bat

# 雙擊或執行即自動啟動 Docker ＋ 背景在席代理 ＋ 開啟瀏覽器
start-wasat.bat
```

需要關閉服務時雙擊 **`stop-wasat.bat`** 即可一併停止背景在席代理與 Docker 容器。

### 方式二：Docker Compose 通用啟動（macOS / Linux / Windows）

```bash
git clone https://github.com/louis71803/WASAT.git
cd WASAT
cp infra/.env.example .env

# （選配）下載官方 2.5D 雙胞胎模型（Castor & Pollux）
python tools/download_official_avatars.py

# 預設模式（直連既有 Firefly III / 本機 LLM）：
docker compose -f infra/docker-compose.yml up -d

# 或從零全家桶一鍵啟動（內含 Firefly III + MariaDB）：
# 請先於 .env 設定 FIREFLY_BASE_URL=http://firefly-core:8080 再執行：
docker compose -f infra/docker-compose.yml --profile with-firefly up -d
```

啟動後打開 **`http://localhost:3000`** 於 **系統設定** 完成綁定（若需選配原生 `litellm` 與 C 加速 `sqlite-vec`，請於 `.env` 設 `INSTALL_OPTIONAL=true` 並以 `--build` 重建）。

### 方式三：本地開發模式（開發者／貢獻者）

請參閱 [`docs/DEV_SETUP_GUIDE.md`](docs/DEV_SETUP_GUIDE.md) 以使用 Conda `wasat` 環境、隔離開發沙盒（Port `18080`）、雙終端機熱重載與完整離線自動化測試（`ruff`、`pytest`、`tsc`、`pnpm build`）。

---

## 設定教學與操作指南導覽表（Setup Guides Hub）

所有詳細步驟獨立收錄於 `docs/guides/zh-TW/`（亦可於網頁 **系統設定** 內直接點擊 **`📖`** 彈窗閱讀）：

| 分類 | 操作指南 | 內容摘要 |
| :--- | :--- | :--- |
| **AI 模型與 Decision** | [AI 模型中心與 Decision 指南](docs/guides/zh-TW/ai-models-setup.md) | 統一供應商連線池、極簡 5 列角色分配、10 檔圖片／PDF 混傳與 Gate 1–4 雙協議（`System One` / `Chat JSON`）。 |
| **AI 五角色白話手冊** | [主對話](docs/guides/zh-TW/role-chat.md) · [背景任務](docs/guides/zh-TW/role-worker.md) · [語意記憶](docs/guides/zh-TW/role-embedding.md) · [視覺多模態](docs/guides/zh-TW/role-vision.md) · [決策閘門](docs/guides/zh-TW/role-decision.md) | 給一般使用者的五角色白話用途、選型建議與用量提醒。 |
| **連網與自適應貼圖** | [安全連網感知與貼圖指南](docs/guides/zh-TW/web-radar-and-stickers.md) | Lv.0–2 連網設定、三層反向防火牆、興趣雷達管理、本機自訂貼圖與 GIPHY/Klipy EMA 自適應頻率。 |
| **Firefly III 記帳** | [Firefly III 整合指南](docs/guides/zh-TW/firefly-setup.md) | 直連既有帳本 vs. `--profile with-firefly` vs. `18080` 沙盒、PAT 建立、多幣別隔離與 HITL 確認。 |
| **Discord 機器人** | [Discord Bot 整合指南](docs/guides/zh-TW/discord-setup.md) | Developer Portal 權限、白名單、`#notify` Emoji 核銷、`#chat` 貼圖／GIF／引用回覆與 6 顆零 Token 指令。 |
| **Google 雙向同步** | [Google OAuth 整合指南](docs/guides/zh-TW/google-oauth-setup.md) | Calendar & Tasks API、3 組 Redirect URI、切換 Production 防 7 天過期與零迴圈雙向同步。 |
| **在席與 20-20-20 微休息** | [宿主機在席與微休息指引](docs/guides/zh-TW/presence-setup.md) | 透明隱私聲明、`start-wasat.bat` / `setup-presence-autostart.bat` 一鍵啟動、20-20-20 節奏與 `BREAK_COMPANION`。 |
| **架構與開發文件** | [系統架構設計書](docs/ARCHITECTURE.md) · [新手引導與互動示範手冊](docs/ONBOARDING_AND_DEMO_GUIDE.md) · [截圖與 Icon 補圖總地圖](docs/guides/images/README.md) | 模組依賴矩陣、SQLite Schema、Spotlight 引導與四幕示範架構、`/ws/cubic` 協議與全站視覺資產清單。 |

---

## 開發路線圖（Roadmap）

- [x] **`v0.1.0` – `v0.22.1`（242 項後端自動化測試全綠）：** 生活核心基建（Firefly III、排程、番茄鐘、習慣熱力圖、Google 雙向同步、日記月報、Discord Bot）、暖陽書房介面與官方品牌識別（L8 方徽／M2 鏡像字標）、Bento 總覽、`zeikar/iki` 2.5D 官方雙胞胎、多軌道邊框像素小精靈、多人格雙層記憶與 L4 雙軌做夢、擬人化 Phase 1–5（Open-Loops、安全連網與三層反向防火牆、動態興趣雷達、自適應貼圖梗圖）、設定頁極簡重塑、真實網址路由、時間線點框編輯、零成本智慧行程分類、SQLite WAL 熱備份與每日快照還原，以及聚光燈新手引導與四幕零寫入互動沙盒示範。
- [ ] **開源清掃與介面細磨（`M15G`）：** 清理舊測試／範例去個人化、其餘頁面微互動精修與選配雙胞胎手動拌嘴。
- [ ] **Phase 2B（實體硬體終端）：** 實體 68×46mm HoloCubic Lua + LVGL App（`holocubic/`），共用 `/ws/cubic` 五態協議。
- [ ] **`v1.0.0` 正式開源封版（`M16`）：** 全站 `react-i18next` 多語系語料提取（`zh-TW` / `en`）與正式釋出。

---

## 開源致謝與靈感來源（Acknowledgements & Inspirations）

W.A.S.A.T. 是以 FastAPI ＋ 單一 SQLite WAL 架構獨立開發的開源專案，謹向以下優秀開源專案致謝：

- **[Firefly III](https://github.com/firefly-iii/firefly-iii)**：成熟的開源複式記帳核心，W.A.S.A.T. 透過官方 REST API v1 零侵入整合。
- **[G4W (MoFrom-FG/G4W)](https://github.com/MoFrom-FG/G4W)**：感謝原作者在個人生活 Agent 循環、主動陪伴反思、L4 長期記憶壓縮（做夢覆盤）與時間線概念上的重要啟發；W.A.S.A.T. 在此基礎上以 FastAPI ＋ 單一 SQLite WAL 架構獨立重構。
- **[Stretchly](https://github.com/hovancik/stretchly)**：感謝這個優秀的開源休息提醒軟體（BSD-2-Clause），啟發了 W.A.S.A.T. 的 20-20-20 護眼微休息、每小時伸展長休息節奏與健康提醒設計。
- **[HoloCubic Apps](https://github.com/clocteck/holocubic-apps)**：提供 68×46mm 桌面終端顯示規格與 Lua + LVGL 生態參考，奠定 `/ws/cubic` 軟硬共用五態協議基礎。
- **[zeikar/iki (`@ikijs/engine`)](https://github.com/zeikar/iki)**：感謝提供輕量高效的 WebGL2 2.5D 角色渲染與動作參數引擎，讓瀏覽器端零負擔呈現即時互動夥伴。

---

## 授權條款（License）

- **原始碼：** 採用 **MIT License** 釋出，詳見 [LICENSE](LICENSE)。
- **官方雙胞胎 2.5D 資產（Castor & Pollux `.iki` 模型）：** 採用 **CC BY-NC-SA 4.0** 授權，詳見 [LICENSE-ASSETS.md](frontend/public/assets/avatar/official/LICENSE-ASSETS.md)。
