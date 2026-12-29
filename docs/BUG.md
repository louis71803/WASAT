# W.A.S.A.T. Bug & UX Issue Tracker (`BUG.md`)

> **最後更新**：2026-12-29（**`v0.18.2` / M15E.2 結案**：`BUG-029`～`BUG-037` 涵蓋 5 項回報問題與分離／合併雙模式、Google Tasks 時間保留等 4 項實機新挖出問題已全數根因修復，待修清單清零！）

---

## 一、待修清單（目前清零）

| ID | 優先級 | 修復難度 | 問題摘要 | 影響模組 | 狀態 |
| :--- | :---: | :---: | :--- | :--- | :---: |
| *(無)* | — | — | 目前所有已知 Bug 已全數結案 | — | ✅ Clean |

---

## 二、歷史已修復封存（已結案）

| ID | 問題摘要 | 狀態 |
| :--- | :--- | :---: |
| **BUG-001 ~ 005** | Port 8000 串線、會話封存刪除、30 天視窗、人設 Modal、輸入換行 | `[x] Resolved (v0.1.1)` |
| **BUG-006 ~ 009** | 單日日曆漏查、1439 分鐘假全天、番茄鐘漂移與時間感、過去日曆混入待辦 | `[x] Resolved (v0.6.1)` |
| **M13A 順修** | `[MM/DD HH:MM]` 時間戳回音 & HoloCubic 待機 `NEXT` 卡在過期舊行程 | `[x] Resolved (v0.8.0)` |
| **BUG-010 ~ 011** | 記帳帳戶 `(TWD)` 後綴正規化 & 核對當前時間與防複讀 | `[x] Resolved (v0.8.1)` |
| **BUG-012 ~ 015** | 空白新對話殭屍草稿、氣泡分段退化、通知中心 Portal 破版、記憶彈出編輯視窗 | `[x] Resolved (v0.9.5)` |
| **BUG-016 ~ 017** | 設定頁在席倒數自動更新 & Windows 雙軌心跳防覆寫 / 32-bit Tick 溢位修正 | `[x] Resolved (v0.10.1)` |
| **BUG-018 ~ 020** | 桌前提醒連通在席、護眼人設聯動與 `#notify` 單行 Emoji 核銷、Firefly 已入帳修改標籤 | `[x] Resolved (v0.10.2)` |
| **BUG-021** | Worker LLM 韌性（60s 逾時、推理 400 `temperature` 重試、`<think>` 剝除、真實探測、空字串金鑰回退）、刪除啟用 Provider 遞補、主動陪伴錯誤警示條與禁降級模板汙染 `#chat` | `[x] Resolved (v0.11.1)` |
| **BUG-022** | L4 做夢注入 `SOUL`/既有 L1/Policies/People/手寫日記、括號安全截斷、L1 `user_explicit` 優先排序、`crud.py` 切開關不誤烙 `manual`、`supersede_fact_keys`、`paused` GC 與一鍵安全去重 `/cleanup` | `[x] Resolved (v0.11.1)` |
| **BUG-023** | 自動每日日誌預設關閉（選配）、通知聚合去重與禁寫醜陋降級樣板；Diary 側欄去 Markdown、頂部儲存鈕防擠壓、本地日期預設與真實 Markdown 預覽 | `[x] Resolved (v0.11.1)` |
| **BUG-024** | 微休息 `active_break` 非阻塞 `create_task` 派發；倒數自然歸零不再自動記 `done` 灌水履約率 | `[x] Resolved (v0.11.1)` |
| **BUG-025** | 安全遺忘墓碑全面覆蓋 `vector_index` 重建與 `hybrid_search` / 自動召回過濾 | `[x] Resolved (v0.11.1)` |
| **BUG-026** | 同 `conversation_id` 串行鎖與 `history.py` 殘缺 `tool_calls` 成對自動修復 | `[x] Resolved (v0.11.1)` |
| **BUG-027** | `EventBus.publish` 單訂閱者例外隔離與 Discord `_safe_send` 防爆 | `[x] Resolved (v0.11.1)` |
| **BUG-028** | 做夢排程讀取 DB 時區與無 `tzdata` 安全回退；`context_guard` / `away_guard` 排除 `done` 與前後 2 天視窗優化 | `[x] Resolved (v0.11.1)` |
| **BUG-029** | 側邊欄 `sticky` 層疊上下文未設 `z-index` 導致 2.5D 浮動頭像蓋住右上角 `🔔` 通知徽章（改 `Sidebar z-30` ＋ 頭像停靠側欄 `z-20`／聊天舞台 `z-[35]` 分層） | `[x] Resolved (v0.18.2)` |
| **BUG-030** | 1080p (`1x DPR`) 浮動頭像「輕點互動」提示因小數 `translate3d`、常駐 `will-change-transform` 與 `-translate-x-1/2` 半像素偏移發糊（全面 `Math.round` 對齊、僅過渡期開 `will-change`、改無 transform flex 置中） | `[x] Resolved (v0.18.2)` |
| **BUG-031** | 純 Web 模式不跳微休息與提醒彈窗：`break_bridge` 誤綁死 `break_notify_discord`、前端缺 `BREAK_COMPANION` 浮動卡且通知 Toast 被番茄鐘每秒 tick 於 `<1s` 覆蓋（新增 `ProactiveMessageEvent.discord_push`、`BreakCompanionToast.tsx`、解耦通知佇列、完整通知內文載入、`CubicHub` 瞬態保護與 `App.tsx` 初次在席心跳） | `[x] Resolved (v0.18.2)` |
| **BUG-032** | 聊天發送偶發跳出 2 行重複訊息：新對話 `onMeta` 設定 `activeConvId` 觸發串流中途 `getConversationDetail` 疊加 `optimisticUserMsg`，以及缺同步 `sendingRef` 鎖與 IME `229` 防護（加 `streamingConvIdRef`、`sendingRef`、IME 防呆、尾端去重與 `tool_call.id` 精準匹配） | `[x] Resolved (v0.18.2)` |
| **BUG-033** | 前端卡死與無回應：`agentStream.ts` 異常提前 EOF 未結算導致 `isStreaming` 永久鎖死、主對話推理模型 `30s` 逾時過短、`11MB .iki` 重複主執行緒 `JSON.parse` 與 `document.body subtree` `MutationObserver` 重排風暴（補齊 `90s` chat 逾時、`loop.py` 例外保底 `done`、`AbortController`+`120s` 看門狗、`loadParsedIkiModel` 實例快取與 WebGL Context Lost 自動恢復） | `[x] Resolved (v0.18.2)` |
| **BUG-034** | Google Tasks 雙向同步將純日期 `T00:00:00.000Z` 覆寫本地 `start_at` 導致 `UTC+8` 待辦誤顯示假 `08:00`（`pull_helpers.py` / `pull_service.py` 保留本地精確提醒時分並跳過無變動寫入，`DashboardTodoCard.tsx` 同步防護） | `[x] Resolved (v0.18.2)` |
| **BUG-035 ~ 037** | 合併模式 Discord 對話／草稿確認即時同步至開啟中 Web 聊天頁（`useAgentExternalSync.ts`）、首屏自動對齊資料庫啟用人格 `avatar_pack_id`（`App.tsx`），以及設定頁啟用 Discord Gateway 握手後自動刷新運行燈號（`DiscordChannelPanel.tsx`） | `[x] Resolved (v0.18.2)` |
