# Milestone 5.5：實機驗收 Bug 修復與 LLM 供應商管理升級

> **背景**：這份指令專門用來一次修完我們第一輪 `http://localhost:5173` 實機驗收抓到的 3 個真實問題，並將「命名 LLM 供應商 ＋ 一鍵拉取 `/v1/models` 模型清單 ＋ LiteLLM YAML 匯入」升級到位。

---

## 1. 先做一個小檢查（確認 PyYAML 已安裝）

因為這次要支援匯入 LiteLLM 的 `config.yaml`，請先確認 `backend/requirements.txt` 有加入 `pyyaml>=6.0.1`（或請 OpenClaw 順手幫你補上並安裝）。

---

## 2. 直接複製貼給 OpenClaw 的修復指令

```text
我已完成 Milestone 5 的首輪實機驗收，抓到 3 個實際操作問題，並已將升級契約更新至 projects/WASAT/docs/ARCHITECTURE.md (v1.4)。
請執行 Milestone 5.5（實機 Bug 修復與 LLM 供應商升級），嚴格遵守 AGENTS.md（單檔 <= 300 行、main.py < 80 行、嚴禁 any、嚴禁 HTML 混寫）與 docs/ARCHITECTURE.md (v1.4)：

【修復 1：HoloCubic 虛擬模擬器與番茄鐘即時同步（根治靜態不動問題）】
1. 後端 scheduler/pomodoro.py：
   - 啟動番茄鐘時必須啟動一個乾淨的 asyncio.Task 背景迴圈，每 1 秒更新 elapsed_sec / remaining_sec 並透過 EventBus 發佈 PomodoroUpdatedEvent（暫停/中止/歸零時正確取消 task；自然歸零時寫入 SQLite pomodoro_sessions 並發佈提醒通知）。
2. 後端 cubic_gateway/hub.py：
   - 確認訂閱 PomodoroUpdatedEvent 並即時將狀態切換/廣播為 POMODORO 封包至所有 /ws/cubic 連線。
   - 新增背景週期任務（由 lifespan 啟停，每 10 秒檢查一次）：當目前處於 IDLE 狀態，依使用者設定時區更新最新 time_str、date_str 與 SQLite 最近一筆未完成排程 next_event，有變動時主動廣播給所有終端（且連線 hello 成功當下也推送最新時間與下一筆日程）。
3. 前端 App.tsx、useCubicStore.ts、IdleView.tsx、PomodoroView.tsx 與 TimelinePage.tsx：
   - 將 /ws/cubic WebSocket 連線啟動搬至最頂層 App.tsx（全域持久連線，切換 Dashboard / Timeline / Agent / Settings 頁絕不斷線重連）。
   - IdleView.tsx 在前端本地補上每秒時鐘同步防呆，避免等待推播空窗期顯示過時時間。
   - TimelinePage.tsx 的番茄鐘區塊即時反映每秒倒數（與後端/WebSocket 同步），並修正切頁回來後也能繼續看到進行中的倒數。

【修復 2：命名 LLM 供應商管理、一鍵拉取 /v1/models、本機免 Key 與 LiteLLM YAML 匯入】
1. 資料庫（core/database.py）：
   - 新增 llm_providers 資料表（id, name, provider_mode, base_url, api_key_encrypted, default_model, cached_models_json, is_active, created_at, updated_at），啟動時自動建表且相容舊庫（若表為空可自動從既有設定遷移建立一筆預設供應商）。
2. 後端（llm/discovery.py, llm/openai_client.py, llm/factory.py, settings/providers.py, settings/router.py）：
   - 在 backend/requirements.txt 加入 pyyaml>=6.0.1 並在 wasat 環境安裝（若尚未安裝）。
   - 本機免 Key 放行：當 base_url 主機為 localhost / 127.0.0.1 / ::1 / host.docker.internal 時，允許 api_key 為空或任意佔位字（自動填入 "local-no-key"），絕不再誤報 "LLM API key is not configured."。
   - POST /api/v1/settings/test-llm 必須接受請求 body 傳入當前表單值（provider_mode, base_url, api_key, model, provider_id），未儲存前即可直接探測連通性（若 api_key 是遮罩值才從資料庫還原）。
   - 新增命名供應商管理端點：GET/POST /api/v1/settings/providers、PUT/DELETE /api/v1/settings/providers/{id}、POST /api/v1/settings/providers/{id}/activate（啟用時同步更新現行 LLM 設定並讓 llm/factory.py 即時讀取）。
   - 新增模型探測端點 POST /api/v1/settings/providers/fetch-models：支援傳入未儲存的表單 base_url 與 api_key，呼叫 GET {base_url}/models（自動處理結尾斜線與 /v1），解析標準 OpenAI JSON（data[].id）回傳可用模型 ID 清單（相容本機 Ollama 11434/v1、LiteLLM Proxy 8989/v1、OpenAI 等）。
   - 新增 LiteLLM 設定檔匯入端點 POST /api/v1/settings/providers/import-litellm-yaml：接收使用者貼上的 LiteLLM config.yaml 文字（搭配可選名稱與 Proxy Base URL，預設 http://127.0.0.1:4000/v1 或使用者填入的 127.0.0.1:8989/v1），安全使用 yaml.safe_load 解析 model_list 中的 model_name，自動建立/更新命名供應商並將所有模型寫入 cached_models_json。
   - （提醒：透過 Proxy URL 連本機 LiteLLM Proxy 時，預設使用 openai_compatible 驅動即可直連並拉取 /v1/models；請在介面加簡短提示說明「LiteLLM Proxy 請選 OpenAI-Compatible，只有直接在 Python 內呼叫原生模型時才選 LiteLLM SDK」。）
3. 前端（SettingsPage.tsx 拆分出獨立子元件 LlmProviderPanel.tsx 以維持單檔 <= 300 行）：
   - 支援新增/命名/編輯/刪除/切換多個供應商（並附快捷預設按鈕：本機 Ollama、本機 LiteLLM Proxy、OpenAI 相容）。
   - 提供「拉取模型清單」按鈕，拉到模型後在 Model 欄位提供下拉選單直接點選（也保留手動輸入自訂模型名稱的能力）。
   - 提供「匯入 LiteLLM config.yaml」折疊面板（貼上 YAML 文字或選擇 .yaml 檔即可一鍵匯入命名供應商與模型清單）。
   - 點「測試連線」或「拉取模型」直接送出表單當下填寫的值，不再要求先存檔。

【修復 3：快速手動記帳幣別未同步導致 Firefly 422 錯誤】
1. 前端 QuickExpenseForm.tsx：
   - 當 /api/v1/finance/options 載入完成取得 accounts 與 currencies 後，必須在 useEffect 中立即將表單的 source_name 設為第一個帳戶、並將 currency 自動同步為該帳戶的 currency_code（例如 Test Bank (USD) -> 自動切為 USD），徹底解決預設寫死 TWD 導致 Firefly 422（currency_code 無效）的問題。
   - 在表單中顯示可切換的「幣別」下拉選單（來源為 Firefly 啟用中的 currencies 清單；切換帳戶時自動帶入該帳戶預設幣別，但也允許使用者手動改選其他已啟用幣別）。
   - 若使用者選擇的幣別與帳戶幣別不同或 Firefly 回傳 422，保留清晰錯誤訊息。

【驗證要求】
1. 後端補上對應單元測試（Pomodoro 1s tick 廣播、IDLE 週期刷新、本機免 Key 測試、/fetch-models 解析 Ollama JSON、import-litellm-yaml 解析、命名供應商切換）。
2. 在 wasat Conda 環境執行 ruff check backend、pytest backend/tests，以及在 frontend/ 執行 pnpm exec tsc --noEmit 與 pnpm build，確認全部零錯誤。
3. 確認所有檔案維持紅線（main.py < 80 行，所有 .py/.ts/.tsx <= 300 行）並更新 docs/PROGRESS.md。

開始前請先輸出修改計畫。
```