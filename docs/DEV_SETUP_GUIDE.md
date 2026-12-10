# W.A.S.A.T. Windows 優先與 Docker 開發指南

> 針對現況量身訂製：**Windows 原生優先開發（把握 GCP 點數衝刺期）**、**安全隔離現有 Zosma 專案**、**零風險保護既有 Firefly III 真實帳本資料**，並保留未來用 Git 同步到 WSL / Linux 的彈性。

---

## 1. 現況盤點：其實你已經省掉一半的準備工作了！

根據目前的環境截圖，你有兩個好消息和兩個必須先拆彈的風險：

* **好消息 1**：你的 Windows 已經裝好並正在執行 **Docker Desktop**，不需要重頭折騰安裝。
* **好消息 2**：你未來只靠 `git push / pull` 在 Windows 與 WSL 之間切換，這是最乾淨的跨平台開發方式，完全避開了跨磁碟讀寫效能低落的問題。
* **風險 1（路徑撞檔）**：`C:\Users\user\.openclaw\workspace` 根目錄目前同時塞了 **OpenClaw 系統檔**（`AGENTS.md`、`SOUL.md`、`USER.md`、`memory/`）以及 **舊專案 Zosma**（`app.py`、`core/`、`ui/`、`modules/`）。
* **風險 2（真實帳本汙染）**：Docker 裡已經跑著一個有真實資料的 `firefly-iii` 容器。開發期若讓 AI Agent 直接連它測試，只要一個迴圈 Bug 就可能灌進幾百筆假帳，毀掉你的真實財務紀錄。

---

## 2. 問題一解方：如何安全隔離 `workspace` 裡的 Zosma 與 W.A.S.A.T.？

**核心原則：不動 Zosma、不動 OpenClaw 根目錄設定檔，為 W.A.S.A.T. 開專屬子資料夾與獨立 Git 倉庫。**

### 立即執行的隔離步驟（3 分鐘搞定）

1. **在 `workspace` 底下建立獨立專案資料夾**：
   ```powershell
   mkdir C:\Users\user\.openclaw\workspace\projects\WASAT
   cd C:\Users\user\.openclaw\workspace\projects\WASAT
   git init
   ```
   * **為什麼放裡面？** 因為它仍在 `.openclaw\workspace` 範圍內，OpenClaw 不需要改任何權限就能直接讀寫；同時與外面的 Zosma 完全物理隔離。
2. **避免外層 Git 誤抓 W.A.S.A.T.**：
   * 打開外層的 `C:\Users\user\.openclaw\workspace\.gitignore`，在最底下加上一行：
     ```gitignore
     projects/
     ```
   * 這樣就算外層原本是 Zosma 的 Git 倉庫，也不會把 W.A.S.A.T. 混進去提交。
3. **避免 `AGENTS.md` 規則打架**：
   * 外層的 `workspace\AGENTS.md`（16 KB）先留著不動，避免影響你原本的 OpenClaw 習慣或 Zosma 設定。
   * 我們會在 `projects\WASAT\AGENT.md` 寫專屬 W.A.S.A.T. 的開發規範；每次開新對話開發時，只要開頭指定 OpenClaw：**「本次任務僅限操作 `projects/WASAT/` 目錄，並嚴格遵守該目錄下的 `AGENT.md` 與 `ARCHITECTURE.md`」** 即可。
4. **Zosma 的後續處理（等 GCP 5 天衝刺結束再做）**：
   * 等之後有空，先把 Zosma 推上 GitHub 備份，再把 Zosma 的程式碼搬進 `projects/zosma/`，讓 `workspace\` 根目錄回歸只放 OpenClaw 系統設定檔的清爽狀態。

---

## 3. 問題二解方：已經有資料的 Firefly III 怎麼辦？

**最重要結論：你「不需要」搬移任何既有資料，也「絕對不要」在開發期直連你現在正在跑的 `firefly-iii`！**

因為 W.A.S.A.T. 與 Firefly III 之間是純 **REST API** 溝通，兩者完全解耦。最安全的做法是採用 **「開發用沙盒（Dev Sandbox）＋ 正式切回現有帳本（Existing Prod）」雙軌模式**：

### 3.1 開發測試階段：另開一個完全獨立的「測試用 Firefly 沙盒」

我們會在 `WASAT/infra/docker-compose.dev.yml` 寫一組**不同容器名稱、不同 Port、不同資料卷（Volume）**的測試用 Firefly III：

| 項目 | 你現有的真實 Firefly III | W.A.S.A.T. 開發測試沙盒 |
| :--- | :--- | :--- |
| **容器群組名** | `firefly-iii`（完全不動它） | `wasat-firefly-dev` |
| **本機 Port** | 你原本的 Port（例如 `80` 或 `8080`） | **`18080`**（保證不撞 Port） |
| **資料庫 Volume** | 你原本的真實資料卷 | `wasat_dev_firefly_db`（隨時可砍掉重練） |
| **用途** | 保護你的真實財務資料 | 放心地讓 AI 狂測記帳、刪帳、預算爆表與報表 |

### 3.2 開發完成、自己真的要用時：改兩行 `.env` 無痛接回真實帳本

等 MVP 測試穩定後，你只需要把 `WASAT/.env` 裡的設定從沙盒切換成你現有的 Firefly III：

```env
# 開發期連沙盒（隨便 AI 亂玩不怕壞）
FIREFLY_BASE_URL=http://localhost:18080
FIREFLY_API_TOKEN=你的沙盒測試Token

# 正式自用期（只要換成這兩行，直接連你現有的真實 Firefly III！）
# FIREFLY_BASE_URL=http://localhost:<你原本Firefly的Port>
# FIREFLY_API_TOKEN=你真實Firefly產生的Personal_Access_Token
```

> **如果之後把 W.A.S.A.T. 後端也放進 Docker 跑呢？**
> 在 Windows Docker Desktop 中，容器內只要把 `localhost` 換成 `host.docker.internal`（即 `http://host.docker.internal:<你原本Firefly的Port>`），就能直接連到你原本正在跑的 `firefly-iii`，完全不需要把兩個專案的 Docker Compose 硬合併！

### 3.3 對開源使用者的完美設計（Docker Compose Profiles）

未來發佈開源時，我們在正式版 `docker-compose.yml` 裡使用 Docker 的 `profiles` 功能，同時滿足兩種開源用戶：
* **已經有 Firefly III 的老手（像你一樣）**：執行 `docker compose up -d` → 只啟動 W.A.S.A.T.，並在 `.env` 填入既有 Firefly 網址。
* **從零開始的新手**：執行 `docker compose --profile with-firefly up -d` → 一鍵把 W.A.S.A.T. + 全新 Firefly III 全部跑起來。

---

## 4. Windows 原生開發：你要安裝哪些相依套件？

這 5 天衝刺期，建議全部在 Windows 的 **PowerShell**（或 VS Code 內建終端機）進行「混合模式開發」——**測試用 Firefly 跑在 Docker，自己寫的後端與前端直接在本機熱重載**。

請在 Windows 確認已安裝以下 4 個工具（Docker Desktop 你已經有了）：

| 工具 | 檢查指令（PowerShell） | 沒裝的話怎麼裝（最簡指令） | 用途 |
| :--- | :--- | :--- | :--- |
| **Docker Desktop** | `docker --version` | ✅ 已安裝並運行中 | 跑 Firefly 測試沙盒與後續打包 |
| **Git for Windows** | `git --version` | `winget install Git.Git` | 版本控制、之後同步到 WSL |
| **Python 3.11+ & `uv`** | `uv --version` | `powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 \| iex"` | 管理 FastAPI 後端與獨立 `.venv`（不汙染系統 Python） |
| **Node.js (LTS)** | `node -v` | `winget install OpenJS.NodeJS.LTS` | 跑 Vite + React + Tailwind 前端（建議再執行 `corepack enable` 啟用 `pnpm`） |

> **不需要裝的東西**：PHP、MySQL/PostgreSQL、Lua 編譯器（全都在 Docker 或 HoloCubic 裡）。

---

## 5. Windows 開發 + 未來 Git 同步 WSL 的兩個防呆小細節

因為你會在 Windows 寫完 `git push`，未來再到 WSL `git pull`，開工第一天請務必先設定好這兩點，避免換行符炸彈：

1. **在 `projects\WASAT\` 根目錄放 `.gitattributes`**（強制統一用 Linux 換行符 `LF`）：
   ```gitattributes
   * text=auto eol=lf
   *.bat text eol=crlf
   *.ps1 text eol=crlf
   ```
2. **確認 `.gitignore` 絕不把敏感與本機檔推上 Git**：
   * 排除 `.env`（你的 API Key、GCP 憑證、Firefly Token）
   * 排除 `.venv/`、`node_modules/`、`*.db`、`*.sqlite3`

---

## 6. 把握 5 天 GCP 點數的「高效率衝刺建議」

既然點數 5 天後到期，別把寶貴的算力與時間花在調環境或微調像素美術，建議按這順序把點數花在刀口上：

1. **Day 1（今天）**：建立 `projects\WASAT\`、定案 `ARCHITECTURE.md` 與 `AGENT.md`、起一個 `18080` Port 的 Firefly 開發沙盒。
2. **Day 2**：讓 OpenClaw 產出 `backend/` 完整骨架（FastAPI + SQLite + APScheduler + Firefly 記帳工具 + 雙軌 LLM 介面 + 單元測試）。
3. **Day 3**：讓 OpenClaw 產出 `frontend/` 統一控制中心（React + Vite + Tailwind：快速記帳卡片、日/週/月時間線、Agent 對話與人設設定頁）。
4. **Day 4**：串接 `cubic_gateway/` WebSocket 與 `holocubic/` Lua 基礎顯示框架（待機狀態 + 記帳彈窗 + 番茄鐘進度條 + 一鍵上傳腳本）。
5. **Day 5**：讓 AI 幫你做整合測試、補齊 Dockerfile、寫完開源版 `README.md` 與 `docker-compose.yml`，推上 GitHub 封存 MVP v0.1！

---

## 7. 立刻可以做的準備動作（約 5 分鐘）

* [ ] 確認你現在真實 `firefly-iii` 佔用的本機 Port 是哪一個（點 Docker Desktop 裡 `firefly-iii` 左邊的 `>` 展開即可看到，確保不跟沙盒 `18080` 衝突）。
* [ ] 在 Windows 確認 `git`、`uv`、`node` 指令都能正常執行。
* [ ] 建好資料夾 `C:\Users\user\.openclaw\workspace\projects\WASAT`，並在 `workspace\.gitignore` 加入 `projects/`。