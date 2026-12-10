# W.A.S.A.T. 衝刺驗收 SOP 與 Milestone 2–5 指令集

> **使用方式**：每完成一個 Milestone → 先做「30 秒即時驗收」→ 做一次 `git commit` 當作存檔點 → 再貼下一個 Milestone 指令給 OpenClaw。

---

## 1. 目前就能看成果：各階段「即時驗收」方式（不用等到 5 個全跑完！）

| 階段 | 現在就能親眼看到的成果 | 驗收方式 |
| :--- | :--- | :--- |
| **Milestone 1（現在）** | 活著的後端服務 + 自動生成的互動式 API 文件 | 啟動後端後開 `http://localhost:8000/docs`，點開 `GET /api/v1/health` 按 **Try it out → Execute** 看回傳 JSON |
| **Milestone 2** | **真的把帳記進 `18080` 沙盒**、測試 Firefly 連線與遮罩設定 | 在 `/docs` 直接呼叫 `POST /api/v1/finance/transactions`，接著切到 `localhost:18080` 親眼看到新帳目出現 |
| **Milestone 3** | 排程 CRUD、時間線統計、番茄鐘倒數與 `/ws/cubic` 推播 | 在 `/docs` 測試建立排程與啟動番茄鐘，並用 `/api/v1/cubic/simulate` 檢查 4 種狀態封包 |
| **Milestone 4** | **跟 Agent 自然語言對話自動記帳與排程** | 在 `/docs` 對 `POST /api/v1/agent/chat` 說「午餐吃拉麵 280 元，明天早上 9 點提醒我開會」看 Tool Calling 生效 |
| **Milestone 5** | 完整統一網頁 Dashboard + 68×46 mm 虛擬 HoloCubic 模擬器 | 啟動 `pnpm dev` 開 `http://localhost:5173`，親眼看記帳瞬間模擬器自動彈出花費圓餅圖 |

### 現在立刻執行的 2 個動作（Milestone 1 驗收 + Git 存檔點）

```powershell
# 1. (可選) 啟動後端親眼驗收 Swagger UI（開瀏覽器看 http://localhost:8000/docs，看完按 Ctrl+C 關閉）
uvicorn app.main:app --app-dir backend --reload --port 8000

# 2. 做 Milestone 1 的 Git 存檔點（先看 status 確認沒有 .env 或 wasat.db！）
git status
git add .
git commit -m "feat(backend): milestone 1 skeleton, config, schemas and health check"
```

---

## 2. 可直接複製貼給 OpenClaw 的後續指令

### Milestone 2：Core DB, Settings & Finance（下一個立刻執行）

```text
Milestone 1 已驗收並 commit，我也在 projects/WASAT/docs/PROGRESS.md 建立了極簡進度看板。
現在執行 Milestone 2（Core DB, Settings & Finance），所有程式碼必須嚴格遵守 AGENTS.md 與 projects/WASAT/docs/ARCHITECTURE.md (v1.2)：

1. 建立核心基礎設施（backend/app/core/）：
   - database.py：SQLite 非同步初始化（啟用 WAL、foreign_keys=ON、busy_timeout=5000），建立 ARCHITECTURE.md 第 3.1 節全部資料表與 messages_fts（FTS5 虛擬表與同步 Trigger）。
   - security.py：Fernet 對稱加密/解密（用於加密存於 SQLite 的 API Key）與遮罩函式（sk-****1234）。
   - events.py：輕量級 Async EventBus（定義 TransactionRecordedEvent、PomodoroUpdatedEvent、ReminderTriggeredEvent、AgentNotificationEvent）。
2. 建立系統設定模組（backend/app/settings/）：
   - service.py 與 router.py：實作 GET/PUT /api/v1/settings（金鑰加密儲存、讀取遮罩）、POST /api/v1/settings/test-firefly（呼叫 Firefly GET /api/v1/about）與 POST /api/v1/settings/test-llm（基礎連通測試骨架）。
3. 建立記帳適配器模組（backend/app/finance/）：
   - client.py、schemas.py、service.py、router.py：封裝 Firefly III REST API v1（新增交易、查詢今日/本月花費、剩餘預算與前 4 大分類聚合，其餘合併為「其他」）。
   - 記帳成功時向 core/events.py 發佈 TransactionRecordedEvent（嚴禁直接 import cubic_gateway）。
   - 降級容錯：若 Firefly 未設定或無法連線，回傳結構化 HTTP 503，絕不讓主服務崩潰。
4. 更新 backend/app/main.py（保持 < 80 行）：在 lifespan 初始化資料庫，掛載 settings 與 finance routers。
5. 撰寫完整測試（backend/tests/）：使用記憶體 SQLite 與 respx Mock 測試資料庫初始化、FTS5、金鑰加解密、EventBus、Settings 與 Finance（零真實網路請求，絕不碰正式帳本）。
6. 全部完成後於 wasat Conda 環境執行 ruff check backend 與 pytest backend/tests 確認全數通過，並更新 docs/PROGRESS.md 的 Milestone 2 勾選狀態。

開始前請先輸出檔案計畫。
```

---

### Milestone 3：Scheduler, Pomodoro & Cubic Gateway

```text
Milestone 2 已驗收並 commit。
現在執行 Milestone 3（Scheduler, Pomodoro & Cubic Gateway），嚴格遵守 AGENTS.md 與 projects/WASAT/docs/ARCHITECTURE.md (v1.2)：

1. 建立排程與番茄鐘模組（backend/app/scheduler/）：
   - engine.py：封裝 APScheduler AsyncIOScheduler，整合進 FastAPI lifespan 單一啟停，實作 max_delay_hours 過期保護視窗，到期時發佈 ReminderTriggeredEvent。
   - pomodoro.py：實作番茄鐘開始/暫停/停止與進度推播（發佈 PomodoroUpdatedEvent），結束時同步寫入 pomodoro_sessions。
   - schemas.py、service.py、router.py：實作 /api/v1/scheduler/items CRUD、/api/v1/scheduler/pomodoro/* 與 /api/v1/timeline?view=day|week|month&date=YYYY-MM-DD（含分類耗時佔比與趨勢統計）。
2. 建立終端閘道模組（backend/app/cubic_gateway/）：
   - protocol.py：嚴格落實 ARCHITECTURE.md 第 4.2 節 /ws/cubic 四態協議與 Unicode 字元數（len(str)）強制截斷（超長補 …），包含 FINANCE_POPUP 子欄位防呆上限（last_tx.title <= 16、category/name <= 8、top_categories <= 4）。
   - state_machine.py 與 hub.py：實作四態切換、TTL 紀錄、心跳 ping/pong、key_event 處理，並訂閱 EventBus 事件（禁止 import agent 或 llm）。
   - router.py：掛載 /ws/cubic、GET /api/v1/cubic/status 與 POST /api/v1/cubic/simulate。
3. 撰寫對應 pytest（含 WebSocket 推播、Unicode 截斷、事件驅動連動與跨午夜排程測試），執行 ruff check backend 與 pytest backend/tests 確認全數通過，並更新 docs/PROGRESS.md。

開始前請先輸出檔案計畫。
```

---

### Milestone 4：Dual-Track LLM & Agent

```text
Milestone 3 已驗收並 commit。
現在執行 Milestone 4（Dual-Track LLM & Agent），嚴格遵守 AGENTS.md、docs/ARCHITECTURE.md (v1.2) 與 docs/REFERENCE_AUDIT.md：

1. 建立雙軌 LLM 抽象層（backend/app/llm/）：
   - base.py：定義 LLMClient Protocol 與統一 Message/ToolCall/LLMResponse/LLMChunk 型別。
   - openai_client.py：預設路徑（使用 openai AsyncOpenAI SDK）。
   - litellm_client.py：選配路徑（延遲 import litellm，未安裝時優雅拋出友善錯誤，絕不影響系統啟動）。
   - factory.py：依資料庫設定動態建立 LLMClient，並補完 settings/test-llm 真實測試。
2. 建立 Agent 核心模組（backend/app/agent/）：
   - persona.py：Markdown 人設管理與 {{USER_NAME}} / {{BOT_NAME}} 變數替換，初始化時建立預設人設。
   - memory.py：L1 用戶畫像（遵循行動驗證原則、保留 previous_value 歷史）與 messages_fts 全文檢索，預留 L2 VectorRetriever Protocol。
   - tools.py：註冊 record_expense、query_finance、create_schedule、list_schedules、start_pomodoro、search_memory。
   - loop.py：參考 REFERENCE_AUDIT.md 的 StepOutcome 受控迴圈（max_steps=6），支援 SSE 串流輸出文字與 tool_call/tool_result 卡片。
   - schemas.py、router.py：實作 /api/v1/agent/chat（SSE）、/conversations、/personas 與 /memory/*。
3. 撰寫 Mock LLM 的完整 pytest（驗證 Tool Calling、max_steps 保護、FTS5 召回與無 litellm 環境啟動），執行 ruff check backend 與 pytest backend/tests 全部通過，並更新 docs/PROGRESS.md。

開始前請先輸出檔案計畫。
```

---

### Milestone 5：Unified React Dashboard & Virtual HoloCubic Simulator

```text
Milestone 4 已驗收並 commit，後端 API 與測試已全數就緒。
現在執行 Milestone 5（Unified React Dashboard & Virtual Cubic），嚴格遵守 AGENTS.md 與 docs/ARCHITECTURE.md (v1.2)：

1. 在 projects/WASAT/frontend/ 使用 pnpm 初始化 Vite + React 18 + TypeScript (strict: true) + Tailwind CSS + Recharts + Zustand + lucide-react，並設定 Vite dev proxy 將 /api 與 /ws 轉發至 http://localhost:8000。
2. 嚴格實作分層目錄（單檔 <= 300 行，禁止使用 any，禁止在元件寫裸 fetch）：
   - src/api/：封裝 client.ts、finance.ts、agent.ts（含 SSE 解析）、scheduler.ts、settings.ts、cubicWs.ts（含指數退避重連與 30s 心跳）。
   - src/stores/：useCubicStore.ts（含 TTL 自動倒數回 IDLE）與 useAppStore.ts（深/淺色主題）。
   - src/components/virtual-cubic/：等比例 68×46mm（aspect-[68/46]）虛擬 HoloCubic 模擬器 + 5 顆模擬實體按鍵（LEFT/RIGHT/UP/DOWN/HOME），完整渲染 IDLE、FINANCE_POPUP（含圓餅圖）、POMODORO（含進度條）、AGENT_NOTIFY 四態。
   - src/pages/：DashboardPage（今日/本月花費卡片 + 快速記帳 + 今日行程 + VirtualCubic）、AgentPage（SSE 對話 + Tool 執行卡片 + 人設與記憶面板）、TimelinePage（日/週/月視圖 + 分類圓餅圖與趨勢柱狀圖 + 待辦清單）、SettingsPage（雙軌 LLM 設定 + Firefly 設定與測試 + 模擬器狀態測試按鈕）。
3. Phase 1 前端維持單一清晰語言（繁體中文介面），不建立 scan_i18n.py。
4. 完成後執行 pnpm exec tsc --noEmit 與 pnpm build 確認零錯誤，並更新 docs/PROGRESS.md。

開始前請先輸出檔案計畫。
```