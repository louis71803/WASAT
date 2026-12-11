# W.A.S.A.T. 衝刺驗收 SOP 與 Milestone 3–5 指令集

> **使用方式**：每完成一個 Milestone → 先做「2 分鐘即時驗收」→ 做一次 `git commit` 當作存檔點 → 再貼下一個 Milestone 指令給 OpenClaw。

---

## 1. Milestone 3 實機驗收 SOP（確認排程、番茄鐘與 WebSocket 即時推播）

### 步驟 A：啟動後端並開 Swagger UI
```powershell
conda activate wasat
cd C:\Users\user\.openclaw\workspace\projects\WASAT
uvicorn app.main:app --app-dir backend --reload --port 8000
```
打開瀏覽器前往 `http://localhost:8000/docs`，依序點 3 個端點驗證：
1. **排程與時間線**：呼叫 `POST /api/v1/scheduler/items` 新增一筆今日排程 → 再呼叫 `GET /api/v1/timeline?view=day&date=2026-12-11` 確認出現在統計裡。
2. **番茄鐘**：呼叫 `POST /api/v1/scheduler/pomodoro/start`（`duration_sec: 1500`）→ 過 3 秒呼叫 `GET /api/v1/scheduler/pomodoro/current` 確認剩餘秒數有在倒數 → 呼叫 `POST /api/v1/scheduler/pomodoro/stop`。
3. **Cubic 模擬推播**：呼叫 `POST /api/v1/cubic/simulate` 測一次 `AGENT_NOTIFY` 或 `FINANCE_POPUP`，確認回傳 200 且超長中文字有自動截斷補 `…`。

### 步驟 B：（可選，超有感！）10 秒實測 WebSocket 即時連動
保持上一個視窗的 Uvicorn 運行，**另開一個 PowerShell** 執行以下短指令連上 `/ws/cubic`：

```powershell
conda activate wasat
python -c "import asyncio, json, websockets
async def main():
    async with websockets.connect('ws://localhost:8000/ws/cubic') as ws:
        await ws.send(json.dumps({'type':'hello','client_type':'virtual_web','device_id':'cli-test'}))
        print('Connected! Waiting for live events...')
        for _ in range(4):
            print('RECV:', await ws.recv())
asyncio.run(main())"
```
連上後立刻去 Swagger UI 按一下 `POST /api/v1/cubic/simulate` 或 `POST /api/v1/scheduler/pomodoro/start`，你會親眼看到 PowerShell 瞬間印出後端自動廣播過來的 JSON 封包，同時 `GET /api/v1/health` 的 `connected_terminals` 會變成 `1`！

### 步驟 C：做 Milestone 3 Git 存檔點
停掉 Uvicorn（`Ctrl+C`），確認沒有抓到敏感檔後 commit：
```powershell
git status
git add .
git commit -m "feat(backend): milestone 3 scheduler, pomodoro, timeline and cubic ws gateway"
```

---

## 2. 可直接複製貼給 OpenClaw 的後續指令

### Milestone 4：Dual-Track LLM、多幣別二次確認記帳 & Agent（下一個立刻執行）

```text
Milestone 3 已驗收並 commit，我已將「多幣別/多帳戶動態查詢」與「Agent 兩階段記帳二次確認（HITL）」更新至 projects/WASAT/docs/ARCHITECTURE.md (v1.3)。
現在執行 Milestone 4（Dual-Track LLM & Agent），嚴格遵守 AGENTS.md、docs/ARCHITECTURE.md (v1.3) 與 docs/REFERENCE_AUDIT.md：

1. 升級 finance/ 支援多幣別（如 TWD / EUR / USD）、多扣款帳戶與兩階段確認（HITL）：
   - 在 core/database.py 補上 transaction_drafts 資料表（status: pending/confirmed/cancelled）。
   - 在 finance/client.py 新增查詢 Firefly 啟用資產帳戶（GET /api/v1/accounts?type=asset）、啟用幣別（GET /api/v1/currencies）與分類（GET /api/v1/categories），並明確區分 Firefly 上游 HTTP 422 欄位驗證錯誤與 HTTP 503 連線異常。
   - 在 finance/service.py & router.py：
     * 新增 GET /api/v1/finance/options 回傳可用扣款帳戶（含各帳戶預設幣別）、幣別與分類。
     * 更新 GET /api/v1/finance/summary 支援 ?currency= 參數與回傳 available_currencies，嚴禁跨幣別金額直接相加。
     * 實作草稿端點 GET/POST /api/v1/finance/drafts、POST /api/v1/finance/drafts/{id}/confirm（支援覆寫帳戶/幣別/金額/分類後寫入 Firefly 並發佈 TransactionRecordedEvent）與 /cancel。
2. 建立雙軌 LLM 抽象層（backend/app/llm/）：
   - base.py：定義 LLMClient Protocol 與統一 Message/ToolCall/LLMResponse/LLMChunk 型別。
   - openai_client.py：預設路徑（使用 openai AsyncOpenAI SDK）。
   - litellm_client.py：選配路徑（延遲 import litellm，未安裝時優雅拋出友善錯誤，絕不影響系統啟動）。
   - factory.py：依資料庫設定動態建立 LLMClient，並補完 settings/test-llm 真實測試。
3. 建立 Agent 核心模組（backend/app/agent/）：
   - persona.py：Markdown 人設管理與 {{USER_NAME}} / {{BOT_NAME}} 變數替換，初始化時建立預設人設（明確指示：記帳前務必先查帳戶/幣別並用 propose_transaction 建立草稿請使用者二次確認，禁止未經確認直接寫入 Firefly）。
   - memory.py：L1 用戶畫像（行動驗證原則、保留 previous_value 歷史）與 messages_fts 全文檢索（注意：trigram tokenizer 在 len(q.strip()) < 3 時自動降級為 LIKE '%q%'，確保 1–2 字中文關鍵字如「拉麵」可命中），並預留 L2 VectorRetriever Protocol。
   - tools.py：註冊 get_finance_options、propose_transaction、confirm_transaction、cancel_transaction_draft、query_finance、create_schedule、list_schedules、start_pomodoro、search_memory。
   - loop.py：參考 REFERENCE_AUDIT.md 的 StepOutcome 受控迴圈（max_steps=6），支援 SSE 串流輸出文字、tool_call/tool_result 卡片與 transaction_draft 待確認卡片。
   - schemas.py、router.py：實作 /api/v1/agent/chat（SSE）、/conversations、/personas 與 /memory/*。
4. 注意 main.py 須持續維持 < 80 行紅線（必要時可將多組 router 註冊抽出乾淨 helper）。
5. 撰寫完整 Mock pytest（驗證多幣別統計不混加、Draft→Confirm 兩階段記帳與覆寫帳戶/幣別、Agent 嚴禁跳過確認直接寫入、max_steps 保護、1–2 字與長字串中文記憶召回、無 litellm 環境啟動、Firefly 422 vs 503 分流），執行 ruff check backend 與 pytest backend/tests 全部通過，並更新 docs/PROGRESS.md。

開始前請先輸出檔案計畫。
```

---

### Milestone 5：Unified React Dashboard & Virtual HoloCubic Simulator

```text
Milestone 4 已驗收並 commit，後端 API 與測試已全數就緒。
現在執行 Milestone 5（Unified React Dashboard & Virtual Cubic），嚴格遵守 AGENTS.md 與 docs/ARCHITECTURE.md (v1.3)：

1. 在 projects/WASAT/frontend/ 使用 pnpm 初始化 Vite + React 18 + TypeScript (strict: true) + Tailwind CSS + Recharts + Zustand + lucide-react，並設定 Vite dev proxy 將 /api 與 /ws 轉發至 http://localhost:8000。
2. 嚴格實作分層目錄（單檔 <= 300 行，禁止使用 any，禁止在元件寫裸 fetch）：
   - src/api/：封裝 client.ts、finance.ts（含 options 與 drafts confirm/cancel）、agent.ts（含 SSE 解析）、scheduler.ts、settings.ts、cubicWs.ts（含指數退避重連與 30s 心跳）。
   - src/stores/：useCubicStore.ts（含 TTL 自動倒數回 IDLE）與 useAppStore.ts（深/淺色主題）。
   - src/components/virtual-cubic/：等比例 68×46mm（aspect-[68/46]）虛擬 HoloCubic 模擬器 + 5 顆模擬實體按鍵（LEFT/RIGHT/UP/DOWN/HOME），完整渲染 IDLE、FINANCE_POPUP（含圓餅圖）、POMODORO（含進度條）、AGENT_NOTIFY 四態。
   - src/pages/：
     * DashboardPage：支援多幣別切換（TWD/EUR/USD）的今日/本月花費卡片 + 快速手動記帳（動態載入 Firefly 帳戶/幣別/分類選單）+ 今日行程 + VirtualCubic。
     * AgentPage：SSE 對話視窗 + Tool 執行卡片 + **互動式記帳二次確認卡片**（可直接修改金額/幣別/扣款帳戶/分類並按「確認入帳」或「取消」，免再浪費 LLM Token）+ 人設與記憶面板。
     * TimelinePage：日/週/月視圖 + 分類圓餅圖與趨勢柱狀圖 + 待辦清單。
     * SettingsPage：雙軌 LLM 設定 + Firefly 設定與測試 + 模擬器狀態測試按鈕。
3. Phase 1 前端維持單一清晰語言（繁體中文介面），不建立 scan_i18n.py。
4. 完成後執行 pnpm exec tsc --noEmit 與 pnpm build 確認零錯誤，並更新 docs/PROGRESS.md。

開始前請先輸出檔案計畫。
```