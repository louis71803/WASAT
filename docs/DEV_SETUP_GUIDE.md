# W.A.S.A.T. 本地開發環境指南（Development Setup Guide）

> 適用於希望參與開發、除錯或自訂擴充的貢獻者（支援 **Windows PowerShell** 與 **WSL / Linux / macOS**），全程以隔離開發沙盒保護您的真實 Firefly III 帳本資料。

---

## 1. 前置工具需求

| 工具 | 檢查指令 | 用途 |
| :--- | :--- | :--- |
| **Git** | `git --version` | 版本控制與跨平台同步 |
| **Conda (Miniconda / Anaconda)** | `conda --version` | 管理跨平台 `wasat` 環境（Python 3.11、Node.js 20+、`pnpm`） |
| **Docker Desktop / Docker Engine** | `docker --version` | 啟動隔離的 Firefly III 開發測試沙盒（Port `18080`）與 Production 打包驗證 |

---

## 2. 建立環境與隔離開發沙盒

```bash
# 1. 複製專案並進入目錄
git clone https://github.com/louis71803/WASAT.git
cd WASAT

# 2. 建立並啟用跨平台 Conda 開發環境
conda env create -f environment.yml
conda activate wasat

# 3. 複製環境變數範本（.env 已納入 .gitignore，絕不提交至 Git）
cp infra/.env.example .env

# 4. 啟動隔離的開發用 Firefly III 沙盒（Port 18080，獨立資料卷 wasat_dev_firefly_db）
docker compose -f infra/docker-compose.dev.yml up -d
```

- **真實帳本保護鐵律**：開發與測試期請一律使用 `http://localhost:18080` 隔離沙盒（或在 `pytest` 中使用內建 Mock），**切勿將開發腳本指向您的真實 Firefly III 帳本**。
- 需要重置沙盒資料時，執行 `docker compose -f infra/docker-compose.dev.yml down -v` 即可清空重建。
- 若需測試官方 2.5D 雙胞胎模型（Castor & Pollux），可執行 `python tools/download_official_avatars.py`（Windows 可直接雙擊 `scripts/download-official-avatars.bat`）。

---

## 3. 啟動本地熱重載（雙終端機）

請在兩個終端機視窗內都先執行 `conda activate wasat`：

```bash
# 終端機 1 — FastAPI 後端（http://localhost:8000，API 文件位於 /docs）
uvicorn app.main:app --app-dir backend --reload --port 8000
```

```bash
# 終端機 2 — Vite + React 前端（http://localhost:5173，自動反向代理 /api 與 /ws）
cd frontend
pnpm install
pnpm dev
```

開啟 **`http://localhost:5173`** 即可存取開發模式介面（側邊欄品牌旁會自動顯示 `DEV` 徽章）。

*(選配) 若需於開發模式測試宿主機在席偵測，可另開終端機執行 `python tools/presence_agent.py --url http://127.0.0.1:8000 --once` 驗證連通性。*

---

## 4. 靜態檢查、測試與建置（提交前必跑）

所有自動化測試皆採記憶體 SQLite 與離線 Mock，**不發送任何真實網路請求**：

```bash
# 後端程式碼檢查與單元測試
ruff check backend
pytest backend/tests

# 前端嚴格型別檢查與正式建置（同步驗證 docs/guides/ 打包）
cd frontend
pnpm exec tsc --noEmit
pnpm build
```

---

## 5. 跨平台換行符與 Git 安全規範

- 倉庫根目錄透過 `.gitattributes` 強制所有文字與原始碼檔（`.py`、`.ts`、`.tsx`、`.md`、`.yml` 等）維持 **UTF-8 + `LF`** 換行符（僅 `.bat` / `.ps1` 例外使用 `CRLF`），確保 Windows 與 WSL / Linux 無縫同步。
- `.gitignore` 與 `.dockerignore` 永久隔離 `.env`、`*.key`、`*.pem`、`data/*.db*`、`data/attachments/` 與個人自訂角色／貼圖，並由 `backend/tests/test_repo_ignore_rules.py` 在每次 `pytest` 時強制把關。
