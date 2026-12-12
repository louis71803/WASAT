# W.A.S.A.T. Phase 2A 執行順序評估與 Milestone 拆解（預算 2,500 控管版）

> **評估基準**：嚴格維持「**1 個 Milestone ＝ 1 個全新 OpenClaw 對話**」與「單檔 ≤ 300 行」紀律，並依難度做模型分流（M9–M11 用 `gemini-4-hydrogen`，M12 雙向同步用 `gemini-4-argon`）。
> **定案順序**：`M7（習慣追蹤，✅）→ M8/8.1（人設主動陪伴＋標籤與L1管理，✅ v0.2.0）→ M9（Discord Bot，🚀）→ M10（Google 單向）→ M11（月報＋可選日記＋sqlite-vec）→ M12（Google 雙向）→ (選配 M13 i18n)`

## 1. 對整體排序的架構審查

### 👍 關鍵決策亮點

1. **先把習慣追蹤（M7）與主動陪伴（M8）做完，再接 Discord（M9）**：Discord Bot 開發完當下就能直接接收「人設主動陪伴推播」並呼叫 `log_habit` 打卡，完全不需要事後回頭改兩次 Discord 模組。
2. **正式版與開發版 Bot 完全隔離 ＋ 即時總開關**：開發期使用獨立的 `Megumin_dev` 測試 Bot，並於設定頁內建免重啟「啟用／停用」總開關，徹底杜絕雙環境搶單或誤寫真實帳本。
3. **把 Google 同步拆成 `M10（單向推送）` 與 `M12（雙向同步）`**：單向推送只靠既有 `EventBus` 監聽事件，開發快、零衝突；把複雜的 `etag` / `syncToken` 雙向衝突處理留到 M12 並升階使用 `gemini-4-argon` 一次寫穩。
4. **把高耗 Token 的 `react-i18next` 多語系放最後（選配 M13）**：先穩穩做完所有 Phase 2A 核心功能，最後依剩餘額度決定是否補上多語系。

## 2. 定案執行順序與狀態總覽（Milestone 7 – 12）

| 階段 | 狀態 | 對應項目 | 核心產出範圍（單一垂直切片） | 推薦模型 | 前置準備（你需手動提供） |
| :--- | :---: | :--- | :--- | :---: | :--- |
| **M7** | ✅ 完成 | **習慣追蹤熱力圖** | `backend/app/habits/`、Agent `log_habit`、獨立 `HabitsPage` 純 SVG 熱力圖與 Streak、打卡推播 Cubic | — | 已完成 |
| **M8 / 8.1** | ✅ 完成 (`v0.2.0`) | **主動陪伴 ＋ 標籤與 L1 管理** | `backend/app/proactive/`（日/週/月、免打擾、Worker）、功能模組開關、人設 CRUD、Optimistic UI + Markdown、Firefly 分類分頁/Tags/Cash Account、L1 行內編輯刪除 | — | 已完成並發佈 `v0.2.0` |
| **M9** | 🚀 進行中 | **Discord Bot 通道** | `backend/app/channels/discord/`（延遲載入 `discord.py`）、設定頁即時啟停開關與加密設定、安全白名單、自然語言對話＋**記帳 HITL 互動按鈕**、5 顆零 Token Slash Commands、訂閱 `ProactiveMessageEvent` 推播、`Dockerfile.backend` 選配套件參數 | `gemini-4-hydrogen` | ✅ 已備妥 `Megumin_dev` Token、User ID 與 Notify Channel ID（開發環境需安裝 `discord.py>=2.4.0`） |
| **M10** | ⏳ 待辦 | **Google 單向推送** | `backend/app/integrations/google/`（純 `httpx` 非同步呼叫）、`external_sync_links` 表、OAuth 2.0 授權與 Token Fernet 加密、監聽 `ScheduleChangedEvent` 即時推送 Calendar & Tasks | `gemini-4-hydrogen` | 開發期使用測試用 Google 帳號（Testing 模式 7 天授權完全足夠）；上線接真實資料再切 Production |
| **M11** | ⏳ 待辦 | **月報 ＋ 可選日記 ＋ `sqlite-vec`** | ① `backend/app/reports/`（彙整收支＋時間線＋習慣＋日記生成月報並推送 Web/Discord）<br>② `backend/app/diary/`（可開關輕量日記模組＋Agent 工具）<br>③ 選配 `sqlite-vec` 向量檢索外掛（未安裝平滑降級 FTS5） | `gemini-4-hydrogen` | 測試向量檢索時需有可用 Embedding API（如 Gemini/OpenAI/Ollama） |
| **M12** | ⏳ 待辦 | **Google 雙向同步** | `APScheduler` 定時增量拉取（`syncToken` / `updatedMin`）、`external_etag` 變更比對、防同步迴圈機制與手動「立即雙向同步」鈕 | `gemini-4-argon` | 沿用 M10 的 OAuth 憑證 |
| *(選配 M13)* | ⏸️ 視額度 | *(前端 `react-i18next` 多語系)* | 前端抽離 `en.json` + `zh-TW.json` 並於導覽列加語系切換鈕（**額度夠再做**） | `gemini-3.8-flash` | 無 |

## 3. 工程防呆提醒

1. **Docker 選配套件支援（M9 補上）**：於 `infra/Dockerfile.backend` 加入 `ARG INSTALL_OPTIONAL=false`，預設維持輕量映像；需要 Discord Bot / LiteLLM SDK 時用 `--build-arg INSTALL_OPTIONAL=true` 建置即可。
2. **嚴守單檔 <= 300 行紅線**：`backend/app/channels/discord/` 依職責拆為 `schemas.py`、`config.py`、`views.py`、`commands.py`、`manager.py`、`router.py` 六個精簡小檔，確保單檔皆 <= 260 行。