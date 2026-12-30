[English](../en/firefly-setup.md) | [繁體中文](../zh-TW/firefly-setup.md) · [← 返回首頁](../../../README.zh-TW.md)

# Firefly III 整合指南

W.A.S.A.T. 以**零侵入（Zero-Intrusion）**方式整合 [Firefly III](https://github.com/firefly-iii/firefly-iii)，所有帳務讀寫一律透過官方 REST API v1（`Authorization: Bearer <PAT>`）溝通，絕不修改 Firefly III 原始碼，也絕不直接連線至 Firefly 底層的 MariaDB / PostgreSQL 資料庫。

---

## 1. 選擇部署路徑（三種模式）

請依您的使用情境選擇最適合的連線方式：

| 部署路徑 | 適用對象 | W.A.S.A.T. 填寫之 Firefly 網址 |
| :--- | :--- | :--- |
| **A. 直連既有 Firefly III** | 宿主機或區域網路內已運行 Firefly III 的使用者 | Docker 後端：`http://host.docker.internal:<your-firefly-port>`<br>本機 Python 後端：`http://localhost:<your-firefly-port>` |
| **B. 全家桶一鍵部署（`--profile with-firefly`）** | 尚未安裝 Firefly III、希望一次建置完整環境的新手 | Docker 後端：`http://firefly-core:8080`<br>瀏覽器介面：`http://localhost:8080` |
| **C. 開發期隔離沙盒（`docker-compose.dev.yml`）** | 開發者或貢獻者測試 AI 記帳功能，零風險保護真實帳本 | 本機 Python 後端：`http://localhost:18080`<br>瀏覽器介面：`http://localhost:18080` |

### 路徑 A：直連既有的 Firefly III（預設推薦）

`infra/docker-compose.yml` 已內建 `host.docker.internal:host-gateway`，容器內的 W.A.S.A.T. 後端可直接連至宿主機原本運行的 Firefly III，無需合併兩個專案的 Compose 檔：

1. 在 `.env` 設定既有實例網址與 Token：
   ```env
   FIREFLY_BASE_URL=http://host.docker.internal:<your-firefly-port>
   FIREFLY_API_TOKEN=<your-firefly-pat>
   ```
   *(若使用本機 Conda / Python 啟動後端而非 Docker，請改用 `http://localhost:<your-firefly-port>`。)*
2. 啟動 W.A.S.A.T. 核心服務（不會重複啟動多餘的 Firefly 容器）：
   ```bash
   docker compose -f infra/docker-compose.yml up -d
   ```

### 路徑 B：一鍵全裝（`--profile with-firefly`）

若您目前沒有 Firefly III，可直接以單一指令同時啟動 W.A.S.A.T. 與獨立的 MariaDB + Firefly III：

1. 在 `.env` 將網址指向容器內部服務名稱：
   ```env
   FIREFLY_BASE_URL=http://firefly-core:8080
   ```
2. 啟動完整服務堆疊：
   ```bash
   docker compose -f infra/docker-compose.yml --profile with-firefly up -d
   ```
3. 開啟 `http://localhost:8080`，完成初次註冊並建立至少一個資產帳戶（Asset Account）與幣別。

### 路徑 C：開發期隔離沙盒（Port `18080`）

開發與測試新工具或 Prompt 時，**切勿將測試腳本或開發環境指向您的真實帳本**。請啟動專屬的 Port `18080` 隔離沙盒（使用獨立資料卷 `wasat_dev_firefly_db`）：

```bash
docker compose -f infra/docker-compose.dev.yml up -d
```

- 透過 `http://localhost:18080` 進入沙盒介面。
- 開發期於 `.env` 保持 `FIREFLY_BASE_URL=http://localhost:18080`。
- 需要清空沙盒重練時執行 `docker compose -f infra/docker-compose.dev.yml down -v` 即可。

---

## 2. 建立 Personal Access Token（PAT）

1. 登入您的 Firefly III 網頁介面。
2. 於左側導覽列點擊 **Options（選項）→ Profile（個人檔案）→ OAuth**。
3. 在 **Personal Access Tokens** 區塊點擊 **Create New Token**。
4. 輸入易於辨識的名稱（例如 `WASAT`），點擊 **Create** 並立即複製產生的 Token。

![Firefly III 建立 Personal Access Token](../images/firefly-pat.png)

5. 任選以下一種方式將 Token 填入 W.A.S.A.T.：
   - **網頁設定頁（推薦）：** 進入 W.A.S.A.T. → **系統設定 → 外觀與外部設定 → Firefly III 記帳連線**，填入 Base URL 與 Personal Access Token（後端以 Fernet 對稱加密存於 SQLite，重新載入時一律遮罩保護），再點擊 **測試連線**。
   - **`.env` 檔案：** 填入 `FIREFLY_BASE_URL` 與 `FIREFLY_API_TOKEN`，並重啟後端（`docker compose -f infra/docker-compose.yml restart wasat-backend`）。

> **優雅降級保障：** 即使 Firefly III 暫時離線或尚未填入 PAT，W.A.S.A.T. 仍可正常啟動與運作，對話、排程、習慣、日記與月報皆不受阻斷。

---

## 3. 多幣別隔離與 HITL 安全邊界

W.A.S.A.T. 在記帳體驗上同時重視精準度與帳本安全：

- **嚴格多幣別隔離：** 總覽統計、本月財務總覽（支援每日折線圖、累計預算線與分類橫向柱狀圖三視圖切換）、Discord `/summary` 與月度報表一律嚴格按幣別（如 `TWD`、`USD`、`EUR`）分組計算，**絕不將不同幣別金額混加**。
- **帳戶原生幣別繼承與後綴正規化：** 記帳時若未特別指定幣別，後端會自動繼承所選資產帳戶的原生幣別；即使 LLM 將選單上的幣別後綴一併帶入帳戶名稱（如 `現金錢包 (TWD)`），後端也會自動正規化並正確對應真實帳戶。
- **HITL（Human-in-the-Loop）兩階段確認記帳與事後修改：**
  1. 在網頁對話或 Discord 隨口提及花費、收入或轉帳（或直接上傳發票／收據照片）時，Agent 會先呼叫 `propose_transaction` 產生一張**可編輯的待確認記帳草稿卡**（支援支出、收入、轉帳、分類與標籤）。
  2. 在您檢視或微調欄位並點擊 **確認入帳**（網頁草稿卡或 Discord `#notify` 確認卡）之前，任何資料皆不會寫入 Firefly III。
  3. **已入帳交易事後修改標籤與欄位：** 入帳後想補加標籤、修改分類或微調摘要？可直接於對話中請 Agent 協助修改（`list_recent_transactions` / `update_transaction`）或透過 `PATCH /api/v1/finance/transactions/{tx_id}` 安全合併更新，不產生重複帳目。
  4. **點擊修改或刪除錯帳：** 點擊總覽頁近期交易列表中的任一項目，即可於彈出視窗直接修改明細（品項、金額、分類、帳戶、標籤等）或刪除此筆錯帳（`DELETE /api/v1/transactions/{id}`）。

<!-- 📸 TODO Screenshot: ![W.A.S.A.T. HITL 兩階段確認記帳卡片](../images/firefly-hitl-card.png) -->

- **80/20 硬安全邊界 — 絕不由 AI 自動建帳戶：** AI Agent 嚴格禁止自動建立 Firefly III 資產帳戶、預算或幣別。帳戶與分類結構等重度設定請於 Firefly 原生網頁完成（可透過 W.A.S.A.T. 總覽頁的快捷深連結一鍵前往），讓 W.A.S.A.T. 專注於高效率日常記帳與洞察分析。
