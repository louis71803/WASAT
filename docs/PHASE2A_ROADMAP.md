# W.A.S.A.T. Phase 2A & 2.5 開發進度與演進路線圖

> **評估基準**：嚴格維持「**1 個 Milestone ＝ 1 個全新 AI 對話**」與「單檔 ≤ 300 行」紀律。
> **最新進度**：`M13B-1 / M13B-2 (v0.9.0) 已正式上線實測 → 下一站啟動 M13C（一次收掉 BUG-012~015 ＋ 宿主機滑鼠/鍵盤在席感知 ＋ 20-20-20 醫學微休息引擎 ＋ HoloCubic BREAK_COMPANION）！`

## 1. Phase 2A 里程碑總覽（Milestone 7 – 12.1 + 11B — 100% 完成）

| 階段 | 狀態 | 對應項目 | 核心產出範圍 | 備註 |
| :--- | :---: | :--- | :--- | :--- |
| **M7** | ✅ 完成 | **習慣追蹤熱力圖** | `habits/`、`HabitsPage` 純 SVG 熱力圖與 Streak | 已上線 |
| **M8 / 8.1** | ✅ 完成 (`v0.2.0`) | **主動陪伴 ＋ 標籤與 L1 管理** | `proactive/`、功能開關、人設 CRUD、Markdown 聊天室、Firefly 標籤、L1 編輯刪除 | 已發版 |
| **M9 / 9.1** | ✅ 完成 | **Discord Bot ＋ 實測強化** | `channels/discord/`（6 顆零 Token 指令）、單輪多筆草稿與隔離、幣別繼承、習慣 `end_date` | 已上線 |
| **M10 / 10.1** | ✅ 完成 (`v0.4.0`) | **提醒人設聯動 ＋ Google 單向推送** | 排程到點提醒人設化、`integrations/google/` 純 `httpx` 單向推送與 Secret 防呆 | 已發版 |
| **M11A / 11.1** | ✅ 完成 (`v0.5.1`) | **週目標習慣 ＋ 日記 ＋ 月報 ＋ 短期記憶修復** | ISO 週習慣、內嵌日記、月度總結報表（含 1 號晚開補跑）、滑動記憶視窗修正 | 已發版 |
| **M12 / 12.1** | ✅ 完成 (`v0.6.1`) | **Google 雙向同步 ＋ Agent 全控 ＋ 時間感修復** | `history.py` 拆分與工具持久化、Agent 排程修改/勾選/刪除、Google 雙向增量拉取與防迴圈、UTC 牆鐘番茄鐘、BUG-006~009 全解 | 已發版 |
| **M11B** | ✅ 完成 | **選配語意向量記憶（L2 Hybrid Search）** | 雙模式 OpenAI 相容 Embedding（`wasat-embed`／外部 API）、雙引擎 `sqlite-vec`/Python 餘弦、Hybrid RRF、可開關自動語意召回 Top-3 | 85/85 pytest 全過 |

## 2. Phase 2.5：活人感體驗、五層記憶演進與具身互動

| 階段 | 狀態 | 對應項目 | 核心產出範圍（單一垂直切片） | 執行結果 / 排程 |
| :--- | :---: | :--- | :--- | :--- |
| **M13A** | ✅ 完成 (`v0.8.0`) | **通道解耦、獨立通知中心、活人氣泡、每日共享主對話** | 獨立 `notifications/` 與履約統計、Discord `#notify`/`#chat` 分流與記帳卡搬家、分段氣泡、Web/Discord 共享每日主對話與跨日自動封存、修時間戳回音與 HoloCubic 過期行程 | 91/91 pytest 全過 |
| **M13A.1** | ✅ 完成 (`v0.8.1`) | **BUG-010 & BUG-011 獨立熱修** | 帳戶幣別後綴 `(TWD)` / `（TWD）` 自動正規化防鎖死廢卡、System Prompt 帳戶格式修正、通道中性提示、核對當前時間與防複讀守則 | 96/96 pytest 全過 |
| **M13B-1** | ✅ 完成 | **情境靜默（選項 B＋L1 規則）＋ 五層記憶 ＋ 自動日誌批註 ＋ Reaction ＋ L4 做夢** | `persona.py` 減壓（194L）、`proactive/context_guard.py` 零 Token 靜默守衛、五層記憶 Schema、靜默自動日誌與獨立頁邊批註、Discord Reaction 監聽、`memory_consolidation/` 雙通道夜間做夢管線 | 101/101 pytest 全過 |
| **M13B-2** | ✅ 完成 (`v0.9.0`) | **兩階段安全遺忘管線 ＋ 前端記憶與做夢中心** | 抽離 `core/locks.py` 與 `agent/finance_tools.py`（`tools.py` 降至 174L）、`forgotten_tombstones` 不可逆雜湊防寫回墓碑、五步兩階段安全遺忘管線、人物與相處策略 CRUD、Markdown 記憶包匯出與前端 `🌙 做夢` 管理中心 | 106/106 pytest 全過 |
| **M13C** | 🚀 **下一站 (`v0.9.5`)** | **實測修復（BUG-012~015）＋ 宿主機在席感知 ＋ 20-20-20 微休息引擎 ＋ Cubic `BREAK_COMPANION`** | 修復殭屍草稿、氣泡分段退化、通知中心 Portal 破版、記憶彈出編輯視窗；新增零依賴 `tools/presence_agent.py`（Windows Tier-1 實測＋macOS/Linux Mock 覆蓋）、健康優先微休息引擎、可隱藏隱私警示與 HoloCubic 陪喝水/伸展第五態 | 推薦 Antigravity (`Gemini 4 Neon High`) |
| **M14** | 📋 壓軸收尾 | **前端 `react-i18next` 多語系語料提取** | 等 Phase 2.5 所有 Web 頁面定型後一次抽離 `zh-TW.json` / `en.json`，封版 `v1.0.0` | 輕量/中階模型 |

## 3. 檔案行數觀察名單（維持 <= 300 行紅線）
- `frontend/src/components/settings/GoogleSyncPanel.tsx`（296 行）→ 日後修改請先拆檔。
- `backend/app/finance/drafts.py`（287 行）→ **M13C 修 `BUG-012` 時請保持極簡或抽離小輔助函式，嚴禁超標**。
- `frontend/src/components/memory/MemoryEntitiesSection.tsx` → M13C 改用 `MemoryEditModal.tsx` 後行數將進一步下降。