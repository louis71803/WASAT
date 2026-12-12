# W.A.S.A.T. Phase 2A 執行順序評估與 Milestone 拆解（預算 2,500 控管版）

> **評估基準**：剩餘額度約 **2,500**、嚴格維持「**1 個 Milestone ＝ 1 個全新 OpenClaw 對話**」與「單檔 ≤ 300 行」紀律。
> **定案順序**：`M7（習慣追蹤，已完成）→ M8（人設主動陪伴＋體驗升級）→ M9（Discord）→ M10（Google 單向）→ M11（月報＋可選日記＋sqlite-vec）→ M12（Google 雙向）→ (選配 M13 i18n)`

## 1. 對整體排序的架構審查

### 👍 關鍵決策亮點

1. **先把習慣追蹤（M7）與主動陪伴（M8）做完，再接 Discord（M9）**：Discord Bot 開發完當下就能直接接收「人設主動陪伴推播」並呼叫 `log_habit` 打卡，完全不需要事後回頭改兩次 Discord 模組。
2. **把 Google 同步拆成 `M10（單向推送）` 與 `M12（雙向同步）`**：單向推送只靠既有 `EventBus` 監聽事件，開發快、零衝突；把複雜的 `etag` / `syncToken` 雙向衝突處理留到 M12，風險控管極佳。
3. **可選模組化設計（開源友善）**：習慣追蹤、主動陪伴、定期回顧與 M11 的日記模組皆由設定頁「功能模組開關」統一控制，使用者不需要的功能可隨時關閉隱藏而不丟失資料。
4. **把高耗 Token 的 `react-i18next` 多語系放最後（選配 M13）**：先穩穩做完所有 Phase 2A 核心功能，最後依剩餘額度決定是否補上多語系。

## 2. 定案執行順序與狀態總覽（Milestone 7 – 12）

| 階段 | 狀態 | 對應項目 | 核心產出範圍（單一垂直切片） | 預估花費區間 | 前置準備（你需手動提供） |
| :--- | :---: | :--- | :--- | :---: | :--- |
| **M7** | ✅ 完成 | **習慣追蹤熱力圖** | `backend/app/habits/`（`habits` + `habit_logs` 表）、Agent `log_habit` 工具、獨立 `HabitsPage` 的 SVG GitHub 熱力圖與 Streak 卡片、打卡觸發 Cubic 開心回饋 | 已完成 | 無 |
| **M8** | 🚀 進行中 | **人設主動陪伴＋體驗與模組開關升級** | `backend/app/proactive/`（支援 `interval/daily/weekly/monthly/cron`、免打擾、選配 Worker 模型）、設定頁模組開關（習慣/陪伴/回顧）、人設完整新增/刪除＋初次對話提示、聊天室 0ms Optimistic UI＋Markdown 渲染、DEV 專屬 Tool 除錯卡與試跑鈕、修復 M7 熱力圖閃動 | ~300–450 | 無（可直接用沙盒與本機/Flash 模型測） |
| **M9** | ⏳ 待辦 | **Discord Bot 通道** | `backend/app/channels/discord/`（延遲載入 `discord.py`）、私訊/Slash 指令對話、**互動按鈕執行記帳 HITL 二次確認**、訂閱 `EventBus` 主動推播人設提醒 | ~350–500 | 需先至 Discord Developer Portal 建立 Bot 並取得 Token |
| **M10** | ⏳ 待辦 | **Google 單向推送** | `backend/app/integrations/google/`（純 `httpx` 非同步呼叫，免裝肥大 SDK）、`external_sync_links` 表、OAuth 2.0 授權與 Token Fernet 加密、監聽 `ScheduleChangedEvent` 即時推送 Calendar & Tasks | ~250–400 | 開發期使用測試用 Google 帳號（Testing 模式 7 天授權完全足夠）；待上線接真實資料時再切 Production 模式即可 |
| **M11** | ⏳ 待辦 | **月報 ＋ 可選日記 ＋ `sqlite-vec`** | ① `backend/app/reports/`（彙整收支＋時間線＋習慣＋日記生成月報並推送 Web/Discord）<br>② `backend/app/diary/`（可於設定頁開關之輕量日記模組，提供 Agent `write_diary` / `search_diary` 工具連結回憶）<br>③ 選配 `sqlite-vec` 向量檢索外掛（未安裝時平滑降級 FTS5） | ~400–550 | 測試向量檢索時需有可用 Embedding API（如 Gemini/OpenAI/Ollama） |
| **M12** | ⏳ 待辦 | **Google 雙向同步** | 補上 `APScheduler` 定時增量拉取（`syncToken` / `updatedMin`）、`external_etag` 變更比對、防同步迴圈機制與手動「立即雙向同步」鈕 | ~250–400 | 沿用 M10 的 OAuth 憑證 |
| *(選配 M13)* | ⏸️ 視額度 | *(前端 `react-i18next` 多語系)* | 前端抽離 `en.json` + `zh-TW.json` 並於導覽列加語系切換鈕（**額度夠再做**） | ~400–600 | 無 |

> **預算控管提示**：M8～M12 剩餘五個核心階段預估落在 **1,550 ～ 2,300**（前提是每個 Milestone 嚴格開全新對話、不累積舊上下文），仍在剩餘 **2,500** 額度內可穩妥完成！

## 3. 工程防呆提醒

1. **Docker 選配套件支援**：將在 M9（`discord.py`）與 M11（`sqlite-vec`）時一併於 `infra/Dockerfile.backend` 補上 `ARG INSTALL_OPTIONAL=false`，讓一般開源用戶維持輕量映像，進階用戶也能一鍵建置進正式容器。
2. **嚴守 300 行紅線**：M8 修改 `AgentPage.tsx`（原 296 行）前，先將氣泡與 Markdown 渲染拆成獨立的 `ChatMessageBubble.tsx`，避免 OpenClaw 來回重構浪費 Token。