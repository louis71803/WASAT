# W.A.S.A.T. Phase 2A 執行順序評估與 Milestone 拆解（預算 2,500 控管版）

> **評估基準**：剩餘額度約 **2,500**、嚴格維持「**1 個 Milestone ＝ 1 個全新 OpenClaw 對話**」與「單檔 ≤ 300 行」紀律。
> **定案順序**：`M7（習慣追蹤）→ M8（人設主動陪伴）→ M9（Discord）→ M10（Google 單向）→ M11（月報 + sqlite-vec）→ M12（Google 雙向）→ (選配 M13 i18n)`

## 1. 對整體排序的架構審查

### 👍 做得非常棒的兩個關鍵決策

1. **先把習慣追蹤與主動陪伴做完，再接 Discord（M9）**：Discord Bot 開發完當下就能直接接收「人設主動陪伴推播」並呼叫 `log_habit` 打卡，完全不需要事後回頭改兩次 Discord 模組。

2. **把 Google 同步拆成 `M10（單向推送）` 與 `M12（雙向同步）`**：單向推送只靠既有 `EventBus` 監聽事件，開發快、零衝突，立刻就能在手機上看到 Agent 排好的行程與待辦；把複雜的 `etag` / `syncToken` 雙向衝突處理留到最後（M12），風險控管極佳。

### 💡 已採納的兩點省 Token 與免重工微調

#### 微調 A：先做 **`M7（習慣追蹤）` → 再做 `M8（主動陪伴）`**

* **原因**：人設主動關懷在生成提醒語句前，先讀取「今天還有哪些習慣沒打卡、今天記帳了沒」當作上下文，講出來的話才真的有溫度又貼近近況，且回覆後可順勢呼叫 `log_habit` 打卡。

* **省工效益**：先完成輕量的 `habits/`（M7），接著做 `proactive/`（M8）時就能**一次把「讀取未完成習慣＋對話打卡」整合到位**，不必先做主動陪伴、做完習慣又回頭重改。

#### 微調 B：把月報、向量與多語系拆開，**`react-i18next` 多語系放最後（選配 M13）**

* `react-i18next` 需要掃過並改寫前端 30+ 個 `.tsx` 檔，是最耗 Token 的工作；留到所有 Phase 2A 功能都穩定後再視剩餘額度決定，避免每新增一個頁面都要雙倍改檔。

## 2. 定案執行順序與預算估計（Milestone 7 – 12）

| 階段 | 對應項目 | 核心產出範圍（單一垂直切片） | 預估花費區間 | 前置準備（你需手動提供） |
| :--- | :--- | :--- | :--- | :--- |
| **M7** | **2. 習慣追蹤熱力圖** | `backend/app/habits/`（`habits` + `habit_logs` 表）、Agent `log_habit` 工具、獨立 `HabitsPage` 的 SVG GitHub 熱力圖與 Streak 卡片、打卡觸發 Cubic 開心回饋 | ~150–250 | 無（純本機開發即可立刻開工） |
| **M8** | **1. 人設主動陪伴引擎** | `backend/app/proactive/`（`proactive_rules` 表 + 免打擾時段 + 選配 Worker 模型設定）、套用 Persona + L1 + 未完成習慣生成對話寫入主聊天串、透過 `/ws/cubic` 同步推播至 Web 與虛擬小電視 | ~250–400 | 無（可直接用沙盒與本機/Flash 模型測） |
| **M9** | **4. Discord Bot 通道** | `backend/app/channels/discord/`（延遲載入 `discord.py`）、私訊/Slash 指令對話、**互動按鈕執行記帳 HITL 二次確認**、訂閱 `EventBus` 主動推播人設提醒 | ~350–500 | 需先至 Discord Developer Portal 建立 Bot 並取得 Token |
| **M10** | **3A. Google 單向推送** | `backend/app/integrations/google/`（純 `httpx` 非同步呼叫，免裝肥大 SDK）、`external_sync_links` 表、OAuth 2.0 授權與 Token Fernet 加密、監聽 `ScheduleChangedEvent` 即時推送 Calendar & Tasks | ~250–400 | 開發期使用測試用 Google 帳號（Testing 模式 7 天授權完全足夠）；待上線接真實資料時再切 Production 模式即可 |
| **M11** | **5A 月報 ＋ 5B `sqlite-vec`** | `backend/app/reports/`（彙整 Firefly 收支＋時間線＋習慣達成率，月底自動產生並推送 Web/Discord）＋ 選配 `sqlite-vec` 向量檢索外掛（未安裝時平滑降級 FTS5） | ~300–450 | 測試向量檢索時需有可用 Embedding API（如 Gemini/OpenAI/Ollama） |
| **M12** | **3B. Google 雙向同步** | 補上 `APScheduler` 定時增量拉取（`syncToken` / `updatedMin`）、`external_etag` 變更比對、防同步迴圈機制與手動「立即雙向同步」鈕 | ~250–400 | 沿用 M10 的 OAuth 憑證 |
| *(選配 M13)* | *(5C. `react-i18next`)* | 前端抽離 `en.json` + `zh-TW.json` 並於導覽列加語系切換鈕（**額度夠再做**） | ~400–600 | 無 |

> **總預算評估**：M7～M12 全部做完預估落在 **1,550 ～ 2,400**（前提是每個 Milestone 嚴格開新對話），可在剩餘 **2,500** 額度內把 Phase 2A 核心功能全部穩穩拿下。

## 3. 開工 M7 前的檢核項

1. **已解鎖 `AGENT.md` / `AGENTS.md` 的 Phase 2A 權限**：允許開發 Phase 2A 模組（`habits/`、`proactive/`、`channels/`、`integrations/`、`reports/`），維持鎖定 Phase 2B（`holocubic/` 實體 Lua）與 Phase 3。
2. **Docker 選配套件支援**：將在 M9（`discord.py`）與 M11（`sqlite-vec`）時一併於 `infra/Dockerfile.backend` 補上 `ARG INSTALL_OPTIONAL=false`，讓一般開源用戶維持輕量映像，進階用戶也能一鍵建置進正式容器。