# W.A.S.A.T. 本機啟動、清理與發佈前驗收指引

> **用途**：給自己看的日常操作手冊（PowerShell / Conda 環境），涵蓋檔案整理、雙終端啟動、全流程手動驗收，以及距離正式 Docker Release (`v0.1.0`) 還差哪些步驟。

---

## 1. 先整理乾淨多餘檔案（一次性清理）

在 `projects\WASAT\` 根目錄執行以下指令，先把 Vite 預設生成的範本檔與已完成的衝刺指令檔刪掉：

```powershell
# 1. 刪除 frontend 內多餘的 Vite 範本 README 與 .gitignore（改由根目錄統一管理）
Remove-Item frontend\README.md -ErrorAction SilentlyContinue
Remove-Item frontend\.gitignore -ErrorAction SilentlyContinue

# 2. 刪除已完成的階段性指令檔（Phase 1 全部完成即可移除）
Remove-Item docs\OPENCLAW_PROMPTS.md -ErrorAction SilentlyContinue

# 3. 確認根目錄 .gitignore 已更新（含 *.tsbuildinfo），再檢查 Git 狀態
git status
```

> 確認 `git status` 中**沒有**出現 `.env`、`data/wasat.db` 或 `frontend/tsconfig.tsbuildinfo` 後，就可以做 Milestone 5 的存檔 commit：
> ```powershell
> git add .
> git commit -m "feat(frontend): milestone 5 unified react dashboard and virtual cubic simulator"
> ```

---

## 2. 本機啟動 W.A.S.A.T.（開發模式雙終端）

### 前置確認：Firefly III 開發沙盒是否開著
```powershell
docker compose -f infra/docker-compose.dev.yml up -d
```
*(沙盒介面：`http://localhost:18080`，完全不影響你原本的真實 Firefly III)*

### 終端機 1：啟動後端（Port `8000`）
開啟第一個 PowerShell，切換到 `projects\WASAT\`：
```powershell
conda activate wasat
uvicorn app.main:app --app-dir backend --reload --port 8000
```
- 成功畫面：出現 `Application startup complete.`
- 後端 API 測試頁：`http://localhost:8000/docs`

### 終端機 2：啟動前端（Port `5173`）
再開第二個 PowerShell，切換到 `projects\WASAT\frontend\`：
```powershell
conda activate wasat
cd frontend
pnpm dev
```
- 成功畫面：出現 `Local: http://localhost:5173/`
- **打開瀏覽器進入：`http://localhost:5173`**

> **小提示**：前端 `vite.config.ts` 已經設定好自動轉發，你在 `5173` 點的所有 `/api` 與 `/ws/cubic` 都會自動連去 `8000` 後端，完全不需要處理 CORS。

---

## 3. 5 分鐘端到端實機驗收清單（趁 GCP 點數還沒到期抓 Bug！）

進入 `http://localhost:5173` 後，照這個順序點一遍，把真實操作中不順手或報錯的地方一次找出來：

1. **設定頁（Settings）**：
   - [ ] 確認 Firefly III 連線按「測試連線」顯示成功（綠燈）。
   - [ ] 填入你的 LLM `Base URL`、`API Key`、`Model`（例如你現有的 LiteLLM 端點或 GCP/OpenAI 相容端點），按「測試連線」確認通過。
   - [ ] 測試切換時區（例如 `Asia/Taipei` ↔ `Europe/Dublin`）並儲存，重整頁面確認設定有保留且 API Key 以遮罩顯示。
   - [ ] 點擊 Cubic 模擬測試按鈕（待機 / 記帳 / 番茄鐘 / 提醒），確認模擬器畫面立即切換。
2. **總覽頁（Dashboard）＋ 虛擬 HoloCubic 連動**：
   - [ ] 確認右上角或模擬器狀態顯示 WebSocket **已連線**。
   - [ ] 測試右側 **快速記帳表單**：帳戶下拉選單有自動撈出沙盒的 `Test Bank`（切換帳戶時幣別會自動連動）。
   - [ ] 送出一筆記帳 → **確認兩件事同時發生**：① Firefly 沙盒新增該筆紀錄；② 畫面上 **68×46 mm 虛擬 HoloCubic 瞬間跳出記帳彈窗與圓餅圖**，並在倒數結束後退回待機！
   - [ ] 點擊模擬器底下的 5 顆實體按鍵（`LEFT / RIGHT / HOME`），確認能手動切頁與關閉彈窗。
3. **智能體頁（Agent）— 兩階段記帳確認（HITL）**：
   - [ ] 在對話框輸入：`我剛花了 250 買晚餐拉麵，幫我記帳`。
   - [ ] 確認 Agent **沒有**直接寫入 Firefly，而是跳出一張**可編輯的「待確認記帳卡片」**。
   - [ ] 在卡片上微調分類或金額後點 **[確認入帳]** → 確認直接寫進 Firefly 並彈出虛擬 Cubic 畫面，且沒有多跑一輪 LLM 對話。
   - [ ] 輸入：`明天下午 3 點提醒我檢查行李` → 確認建立排程成功。
   - [ ] 檢查右側「用戶畫像」與「記憶搜尋」（試搜 `拉麵` 確認 2 字中文搜得到）。
4. **時間線頁（Timeline）**：
   - [ ] 切換 `日 / 週 / 月` 視圖，確認剛才由 Agent 建立的排程有出現。
   - [ ] 啟動一顆番茄鐘 → 確認虛擬 HoloCubic 切換到**番茄鐘倒數進度條**，且按暫停/中止同步反應。

---

## 4. 關於 Docker 打包與正式發佈（距離 Release v0.1.0 還差多少？）

### 問題：終端機 1（8000）和終端機 2（5173）之後會包進 Docker 嗎？
**會！一定會包進 Docker，絕不會叫一般開源使用者開兩個終端機跑 Conda 和 `pnpm dev`。**

- **現在開雙終端的原因**：是為了**開發與除錯**——改一行 Python 或 React 只要 1 秒就熱重載看到畫面，不用每次改一個按鈕就重包 Docker 映像檔（包一次要 1–3 分鐘）。
- **給使用者用的最終形態（Production Docker）**：
  - `backend/` 會打包成一個輕量 Python 容器（`wasat-backend`）。
  - `frontend/` 會用 `pnpm build` 編成純靜態檔，放進超輕量 **Nginx 容器**（`wasat-frontend`，對外開單一入口 Port `3000`，自動把 `/api` 與 `/ws` 內部轉發給後端）。
  - 一般使用者（或你自己正式部署）未來只要**一行指令**：
    - 已經有 Firefly III 的人：`docker compose -f infra/docker-compose.yml up -d`
    - 沒有 Firefly III 的新手：`docker compose -f infra/docker-compose.yml --profile with-firefly up -d`
    - 然後直接打開瀏覽器 `http://localhost:3000` 就搞定，**完全不用裝 Python、Conda 或 Node.js**！

### 距離發佈 `v0.1.0` Release 還差什麼？
其實已經完成 **85%** 了，只剩最後一小步（**Milestone 6：打包與收尾**）：
1. **先做完上面的 5 分鐘實機驗收**：把剛跑起來看到的真實 UI/API 小問題（例如畫面跑版、Firefly 欄位細節、SSE 串流微調）趁 GCP 點數還沒到期修乾淨。
2. **請 OpenClaw 補齊正式 Docker 打包檔**：
   - `infra/Dockerfile.backend`
   - `infra/Dockerfile.frontend` + `infra/nginx.conf`
   - `infra/docker-compose.yml`（支援 `--profile with-firefly` 與既有 Firefly 直連）
3. **補上開源標準檔**：加入 `LICENSE`（建議 MIT）、截圖放進 `README.md`，用 `docker compose up -d --build` 實測一次全容器啟動無誤，就能推上 GitHub 發佈 **`v0.1.0`**！