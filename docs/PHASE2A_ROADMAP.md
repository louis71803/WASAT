# W.A.S.A.T. Phase 2A & 2.5 開發進度與演進路線圖

> **評估基準**：嚴格維持「**1 個 Milestone ＝ 1 個全新 AI 對話**」與「單檔 ≤ 300 行」紀律。
> **目前版本**：**`v0.10.1`**（Phase 2.5 核心功能與 Windows 本機在席熱修全數達陣！i18n 語料提取依規劃順延至核心新功能定型後再收尾）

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

## 2. Phase 2.5：活人感體驗、五層記憶演進與具身互動（M13A–C.1 完成，現版 `v0.10.1`）

| 階段 | 狀態 | 對應項目 | 核心產出範圍（單一垂直切片） | 執行結果 / 排程 |
| :--- | :---: | :--- | :--- | :--- |
| **M13A** | ✅ 完成 (`v0.8.0`) | **通道解耦、獨立通知中心、活人氣泡、每日共享主對話** | 獨立 `notifications/` 與履約統計、Discord `#notify`/`#chat` 分流與記帳卡搬家、分段氣泡、Web/Discord 共享每日主對話與跨日自動封存、修時間戳回音與 HoloCubic 過期行程 | 91/91 pytest 全過 |
| **M13A.1** | ✅ 完成 (`v0.8.1`) | **BUG-010 & BUG-011 獨立熱修** | 帳戶幣別後綴 `(TWD)` / `（TWD）` 自動正規化防鎖死廢卡、System Prompt 帳戶格式修正、通道中性提示、核對當前時間與防複讀守則 | 96/96 pytest 全過 |
| **M13B-1** | ✅ 完成 | **情境靜默（選項 B＋L1 規則）＋ 五層記憶 ＋ 自動日誌批註 ＋ Reaction ＋ L4 做夢** | `persona.py` 減壓（194L）、`proactive/context_guard.py` 零 Token 靜默守衛、五層記憶 Schema、靜默自動日誌與獨立頁邊批註、Discord Reaction 監聽、`memory_consolidation/` 雙通道夜間做夢管線 | 101/101 pytest 全過 |
| **M13B-2** | ✅ 完成 (`v0.9.0`) | **兩階段安全遺忘管線 ＋ 前端記憶與做夢中心** | 抽離 `core/locks.py` 與 `agent/finance_tools.py`（`tools.py` 降至 174L）、`forgotten_tombstones` 不可逆雜湊防寫回墓碑、五步兩階段安全遺忘管線、人物與相處策略 CRUD、Markdown 記憶包匯出與前端 `🌙 做夢` 管理中心 | 106/106 pytest 全過 |
| **M13C / C.1** | ✅ 完成 (`v0.10.1`) | **實測修復 ＋ 宿主機在席感知 ＋ 20-20-20 微休息 ＋ Cubic `BREAK_COMPANION`** | 修復 `BUG-012`～`BUG-017`；零依賴 `tools/presence_agent.py`（雙軌防覆寫＋32-bit Tick 修正）、`backend/app/presence/` 健康優先微休息引擎、設定頁即時倒數、HoloCubic 第五態與倉庫忽略防機密外洩測試 | 現行版本 `v0.10.1` |

## 3. 後續演進排程（M14 起 — 視討論定案拆單）

| 階段 | 狀態 | 對應項目 | 核心產出範圍 | 備註 |
| :--- | :---: | :--- | :--- | :--- |
| **M14** | 💬 **討論規劃中** | **多模態圖片／PDF 閱讀 ＋ 選配 `gemini-decision-2` 決策閘門** | Web／Discord 上傳圖片與 PDF（發票收據記帳、海報／課表排程、文件問答）＋ 選配 `DecisionClient`（前哨路由、Firefly 白名單分類鎖定、即時讀空氣、安全遺忘機率鎖） | 詳見 `docs/M14_DECISION_AND_MULTIMODAL_PLAN.md` |
| **M15+** | ⏳ 順延至核心定型後 | **前端 `react-i18next` 多語系語料提取 (`v1.0.0`)** | 抽離 `zh-TW.json` / `en.json`、導覽列語系切換、開源正式大版發佈 | 避免提前鎖死 UI 文案 |
| **Phase 2B / 3** | 🔒 待硬體到貨 | **實體 HoloCubic Lua App ＋ 語音桌寵** | `holocubic/package/`（共用 `/ws/cubic` 五態）、Push-to-Talk STT、像素桌寵與音樂律動 | 維持鎖定 |

## 4. 檔案行數觀察名單（維持 <= 300 行紅線）
- `frontend/src/components/settings/GoogleSyncPanel.tsx`（296 行）→ 日後修改請保持精簡或適度拆檔。