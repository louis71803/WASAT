# W.A.S.A.T. Bug & UX Issue Tracker (`BUG.md`)

> **最後更新**：2026-12-21（結案 `BUG-021`～`BUG-028` 於 `v0.11.1` / Milestone 13D.1 深度健檢與韌性加固）  
> **目前待修目標階段**：無（所有已知 Bug 已結案）

---

## 一、已完成修復清單（Milestone 13D.1 — `v0.11.1`）

| ID | 優先級 | 修復難度 | 問題摘要 | 影響模組 | 狀態 |
| :--- | :---: | :---: | :--- | :--- | :---: |
| **BUG-021** | 🔴 P0 | ⭐⭐ 適中 | Worker LLM 韌性（60s 逾時、推理模型 400 `temperature` 自動重試、`<think>` 剝除、真實 Chat 探測、`roles.py` 空字串金鑰回退、刪除 active Provider 自動遞補）、主動陪伴 `last_llm_error` 可觀測且禁止降級模板汙染 `#chat` | `llm/{text_utils,openai_client,litellm_client,factory,roles}.py`、`proactive/{helpers,service,schemas}.py`、`settings/providers.py`、`ProactiveCompanionPanel.tsx` | `[x] Resolved (v0.11.1)` |
| **BUG-022** | 🔴 P0 | ⭐⭐ 適中 | L1 `user_explicit` 永遠優先排序；策略僅切 `active` 保留原 `source`；L4 做夢注入 `SOUL`/既有 L1/Policies/People 與手寫日記；括號安全截斷、`supersede_fact_keys`/`expires_at`、`paused` 自動 GC 與一鍵安全去重 `/cleanup` | `memory_consolidation/{context_loader,prompts,dreamer,store,crud,cleanup,router}.py`、`agent/memory.py`、`MemoryEntitiesSection.tsx`、`MemoryDreamingPanel.tsx` | `[x] Resolved (v0.11.1)` |
| **BUG-023** | 🟠 P1 | ⭐ 輕量 | 自動每日日誌預設關閉（選配）＋手寫日記直通做夢萃取、`digest.py` 通知聚合計次與 LLM 失敗略過、月報優先採納手寫日記；Diary 側欄去 Markdown、頂部儲存鈕防擠壓、本地日期預設與真實 Markdown 預覽 | `memory_consolidation/{digest,overview,scheduler}.py`、`diary/service.py`、`common/SimpleMarkdown.tsx`、`diary/{DiarySidebar,DiaryWorkspace}.tsx` | `[x] Resolved (v0.11.1)` |
| **BUG-024** | 🔴 P0 | ⭐ 輕量 | `BreakTriggeredEvent` 改為先賦值 `self.active_break` 再非阻塞背景派發；微休息自然倒數歸零不再假標 `done`，維持真實履約率 | `presence/{engine,break_ops}.py` | `[x] Resolved (v0.11.1)` |
| **BUG-025** | 🔴 P0 | ⭐ 輕量 | 安全遺忘墓碑補進 `vector_index.py`（單筆索引與全量重建）及 `hybrid_search.py`（混合檢索與自動召回），徹底防止已遺忘內容死灰復燃 | `agent/{tombstones,vector_index,hybrid_search}.py` | `[x] Resolved (v0.11.1)` |
| **BUG-026** | 🔴 P0 | ⭐ 輕量 | 新增 `core/locks.py` per-conversation 串行鎖，並於 `agent/history.py` 補上成對 `tool_calls` 校驗修復殘缺工具呼叫紀錄 | `core/locks.py`、`agent/{loop,history}.py` | `[x] Resolved (v0.11.1)` |
| **BUG-027** | 🟠 P1 | ⭐ 輕量 | `EventBus.publish` 單訂閱者例外隔離，並為 `notify_dispatch.py` 所有 Discord `send` 補上例外保護 | `core/events.py`、`channels/discord/notify_dispatch.py` | `[x] Resolved (v0.11.1)` |
| **BUG-028** | 🟠 P1 | ⭐ 輕量 | L4 做夢排程讀取 DB 時區並使用 Windows `tzdata` 安全偏移回退；`context_guard` / `away_guard` 排除 `done` 行程並限縮前後 2 天視窗 | `core/lifespan.py`、`memory_consolidation/scheduler.py`、`proactive/context_guard.py`、`presence/away_guard.py` | `[x] Resolved (v0.11.1)` |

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
