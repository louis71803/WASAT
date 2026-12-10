# W.A.S.A.T. OpenClaw 開工指令集（Phase 1 衝刺用）

> **使用方式**：依序一個 Milestone 貼一段指令給 OpenClaw。每完成一個 Milestone 且測試全過（`pytest` / `ruff` / `pnpm build`）後，務必先做一次 `git commit` 存檔，再進下一個 Milestone。

---

## 0. 開工前 60 秒最終檢查（在 PowerShell 執行）

1. **確認 Python 套件已安裝**（若剛剛還沒跑過）：
   ```powershell
   conda activate wasat
   cd C:\Users\user\.openclaw\workspace\projects\WASAT
   pip install -r backend/requirements.txt -r backend/requirements-dev.txt
   ```
2. **存下乾淨的初始 Git 存檔點**（確認 `_references/` 在 VS Code 呈現灰色代表已被忽略）：
   ```powershell
   git add .
   git commit -m "chore: init WASAT docs, conda env and firefly dev sandbox"
   ```
3. **複製開發環境變數檔**（`18080` 沙盒已經跑起來了，待會打開 `http://localhost:18080` 建個假帳號拿 PAT 填入即可）：
   ```powershell
   copy infra\.env.example .env
   ```

---

## Milestone 0：開源結構稽核報表（建議第一個貼，省後續 Token）

> 若 `_references/` 已放好 `Aggie` 與 `holocubic-apps`，先跑這段讓 OpenClaw 提取精華並固定下來，之後寫碼就不再去翻雜亂原碼。

```text
請先閱讀根目錄的 AGENTS.md、SOUL.md、USER.md，以及 projects/WASAT/docs/ARCHITECTURE.md。

現在執行 Milestone 0（Reference Audit）：
1. 僅讀取 projects/WASAT/_references/ 下的白名單檔案：
   - Aggie/runtime/app/agent_loop.py、reflect/、memory/、sche_tasks/
   - holocubic-apps/README.md、README_LUA.md、README_LVGL.md、weather/package/、2048/package/
   （嚴禁讀取 Aggie 的 desktop/、tools/、G4W-data/、G4W-embedding/、simphtml.py、mykey.py）
2. 產出一份精簡的 projects/WASAT/docs/REFERENCE_AUDIT.md，整理：
   - Aggie 值得借鏡的反思/用戶畫像/對話轉排程 Prompt 設計，以及它原本排程的缺陷與我們改用 SQLite + APScheduler 的對應解法。
   - 核對 HoloCubic Lua/LVGL 規範，確認 docs/ARCHITECTURE.md 第 4.2 節的 /ws/cubic 協議與字數上限是否完全相容，若有建議微調請列出。
3. 本階段只產出 docs/REFERENCE_AUDIT.md，暫不動手寫程式碼。動工前先給我簡短計畫。
```

---

## Milestone 1：後端最小骨架與 Health API

```text
現在執行 Milestone 1（Backend Skeleton & Health Check），所有程式碼必須嚴格遵守 AGENTS.md 與 projects/WASAT/docs/ARCHITECTURE.md：
1. 在 projects/WASAT/backend/ 建立基礎套件結構：
   - app/core/config.py（Pydantic BaseSettings，讀取專案根目錄 .env，全部使用 pathlib.Path）
   - app/core/schemas.py（共用健康檢查與錯誤回應模型）
   - app/main.py（維持 < 80 行，含 Lifespan、CORS 與 GET /api/v1/health）
   - tests/test_health.py（驗證 GET /api/v1/health 回傳 200）
2. 完成後請在 wasat Conda 環境下執行 `ruff check backend` 與 `pytest backend/tests` 確認全數通過。
開始前請先輸出檔案計畫。
```

---

## Milestone 2：核心 SQLite (WAL + FTS5)、Settings 與 Firefly Finance 模組

```text
Milestone 1 已確認完成。現在執行 Milestone 2（Core DB, Settings & Finance Adapter）：
1. 實作 app/core/database.py（SQLite WAL 模式、foreign_keys=ON、建立 ARCHITECTURE.md 第 3.1 節的 8 張核心表與 messages_fts 同步 Trigger）、app/core/security.py（Fernet 加解密與金鑰遮罩）、app/core/events.py（Async EventBus）。
2. 實作 app/settings/（GET/PUT /api/v1/settings 含遮罩回傳、POST /test-firefly、POST /test-llm）。
3. 實作 app/finance/（client.py、schemas.py、service.py、router.py）：封裝 Firefly III REST API v1（新增交易、今日/本月花費與前 4 大分類聚合、剩餘預算），記帳成功時透過 EventBus 發佈 TransactionRecordedEvent；未設定 Firefly 或連線失敗時優雅降級不崩潰。
4. 撰寫完整的 pytest（使用記憶體 SQLite 與 respx Mock Firefly，嚴禁發出真實請求到正式 Firefly）。
開始前請先輸出計畫，完成後跑 `ruff check` 與 `pytest`。
```

---

## Milestone 3：排程、番茄鐘、時間線與 Cubic Gateway (`/ws/cubic`)

```text
Milestone 2 已確認完成。現在執行 Milestone 3（Scheduler, Pomodoro & Cubic Gateway）：
1. 實作 app/scheduler/（APScheduler engine、schedule_items CRUD、日/週/月 /api/v1/timeline 統計聚合、Pomodoro 狀態與計時推播），到期提醒與番茄鐘進度透過 EventBus 發佈。
2. 實作 app/cubic_gateway/（protocol.py 嚴格強制 ARCHITECTURE.md 第 4.2 節字串與 top_categories<=4 長度上限、state_machine.py 四態引擎、hub.py WebSocket 連線管理與心跳、router.py 提供 /ws/cubic、GET /api/v1/cubic/status、POST /api/v1/cubic/simulate）。
3. 讓 cubic_gateway 訂閱 EventBus 的記帳/番茄鐘/提醒事件，確保不直接 import finance/scheduler/agent。
4. 撰寫 pytest 測試排程、時間線統計、EventBus 連動與 WebSocket 四態推播及長度截斷保護。
開始前請先輸出計畫，完成後跑 `ruff check` 與 `pytest`。
```

---

## Milestone 4：雙軌 LLM 與 Agent 對話核心

```text
Milestone 3 已確認完成。現在執行 Milestone 4（Dual-Track LLM & Agent Core）：
1. 實作 app/llm/（base.py 抽象介面、openai_client.py 預設路徑、litellm_client.py 延遲 import 選配路徑、factory.py），確保未安裝 litellm 時主服務與測試零報錯。
2. 實作 app/agent/：
   - persona.py（Markdown 人設預設與變數替換）
   - memory.py（L1 用戶畫像與變更歷史 + FTS5 全文檢索）
   - tools.py（註冊 record_expense、query_finance、create_schedule、list_schedules、start_pomodoro、search_memory）
   - loop.py（Tool Calling 迴圈含 max_steps=6 保護、SSE 串流）
   - router.py（/api/v1/agent/*）
3. 撰寫 pytest（Mock LLMClient，驗證 Tool Calling 記帳與建排程能正確呼叫對應服務並觸發 EventBus）。
開始前請先輸出計畫，完成後跑 `ruff check` 與 `pytest`。
```

---

## Milestone 5：Vite + React 統一中控台與 68×46 mm 虛擬 HoloCubic 模擬器

```text
後端核心已完成。現在執行 Milestone 5（Unified Web Dashboard & Virtual Cubic Simulator）：
1. 在 projects/WASAT/frontend/ 使用 pnpm 初始化 Vite + React + TypeScript（strict: true）+ Tailwind CSS + Recharts + Zustand + lucide-react。
2. 依 ARCHITECTURE.md 第 5.1 節建立分層目錄，所有 API 呼叫集中於 src/api/（嚴禁元件內裸寫 fetch）。
3. 實作四大頁面：DashboardPage（花費總覽與快速記帳）、AgentPage（串流對話 + Tool 執行卡片 + 人設/畫像/記憶檢索）、TimelinePage（日/週/月時間線與分類圓餅/趨勢圖 + 待辦清單）、SettingsPage（LLM 雙軌設定、Firefly 連線測試、Cubic 模擬觸發按鈕）。
4. 實作 components/virtual-cubic/（等比例 68×46 mm 外框 + 5 顆實體模擬鍵 L/R/U/D/HOME），透過 /ws/cubic 即時渲染 IDLE、FINANCE_POPUP、POMODORO、AGENT_NOTIFY 四種畫面與 TTL 自動倒數返回待機。
5. 完成後執行 `pnpm tsc --noEmit` 與 `pnpm build` 確認零錯誤。
開始前請先輸出計畫。
```