# W.A.S.A.T. Phase 2A & 2.5 開發進度與演進路線圖

> **評估基準**：嚴格維持「**1 個 Milestone ＝ 1 個全新 AI 對話**」與「單檔 ≤ 300 行」紀律。
> **目前版本**：**`v0.10.2`**（120/120 pytest 全過！`BUG-018`～`BUG-020` 全數結案）

## 1. Phase 2A 里程碑總覽（Milestone 7 – 12.1 + 11B — 100% 完成）

| 階段 | 狀態 | 對應項目 | 核心產出範圍 | 備註 |
| :--- | :---: | :--- | :--- | :--- |
| **M7 – M12.1** | ✅ 完成 (`v0.6.1`) | **習慣熱力圖 ＋ 主動陪伴 ＋ Discord ＋ Google 雙向同步 ＋ 日記 ＋ 月報** | 完整個人生活與雙向同步閉環 | 已上線 |
| **M11B** | ✅ 完成 | **選配語意向量記憶（L2 Hybrid Search）** | OpenAI 相容 Embedding、雙引擎 `sqlite-vec`/Python 餘弦、RRF 與自動召回 Top-3 | 85/85 全過 |

## 2. Phase 2.5：活人感體驗、五層記憶演進、在席感知與模型路由中心（現行衝刺）

| 階段 | 狀態 | 對應項目 | 核心產出範圍（單一垂直切片） | 執行結果 / 排程 |
| :--- | :---: | :--- | :--- | :--- |
| **M13A / A.1** | ✅ 完成 (`v0.8.1`) | **通道解耦、通知中心、活人氣泡、每日共享主串 ＋ 帳戶後綴正規化** | 獨立 `notifications/`、Discord 分流、分段氣泡、共享每日主串、`BUG-010/011` | 96/96 全過 |
| **M13B-1 / B-2** | ✅ 完成 (`v0.9.0`) | **情境靜默 ＋ 五層記憶 ＋ 日記批註 ＋ L4 做夢 ＋ 安全遺忘管線** | 選項 B＋L1 靜默守衛、Discord Reaction、L4 做夢、兩階段安全遺忘與雜湊墓碑、`🌙 做夢`中心 | 106/106 全過 |
| **M13C / C.1 / C.2** | ✅ 完成 (`v0.10.2`) | **宿主機在席感知 ＋ 20-20-20 微休息 ＋ Cubic 第五態 ＋ 護眼人設聯動與已入帳改標籤** | `tools/presence_agent.py`、20-20-20 微休息、`BREAK_COMPANION`、防誤忽略與機密外洩測試、`#notify` 單行 Emoji 核銷、`PATCH` 修改已入帳交易 | **120/120 全過 (`v0.10.2`)** |
| **M13D** | 🎯 **下一站 (`v0.11.0`)** | **統一 AI 供應商連線池 ＋ 五角色模型路由中心** | 整併散落 3 處之供應商設定、修復模型列表 8 筆截斷 Bug、開放 `chat / worker / embedding / vision / decision` 五角色完整下拉選單與單角色連線測試、`Proactive` 與 `Semantic` 面板瘦身 | 詳見 `docs/M13D_MODEL_HUB_PROMPT.md` |

## 3. 後續演進排程（M14 起）

| 階段 | 狀態 | 對應項目 | 核心產出範圍 | 備註 |
| :--- | :---: | :--- | :--- | :--- |
| **M14A** | ⏳ 待 M13D 後啟動 | **多模態圖片與 PDF 閱讀（Web ＋ Discord）** | 複用 M13D `vision` 角色：Web 上傳/`Ctrl+V` 貼圖、Discord 圖片/PDF 附件、發票拍張照出記帳草稿、海報轉行程、`pypdf` 混合閱讀 | 直接插上 M13D `vision` 插槽 |
| **M14B** | ⏳ 待 M14A 後啟動 | **選配 Decision 決策閘門（OpenAI 相容）** | 複用 M13D `decision` 角色：對話前置工具路由、即時讀空氣、Firefly 分類鎖定、安全遺忘確認鎖（一般大眾與自架 Proxy 皆開箱相容） | 直接插上 M13D `decision` 插槽 |
| **M15+** | ⏳ 核心定型後 | **前端 `react-i18next` 多語系語料提取 (`v1.0.0`)** | 抽離 `zh-TW.json` / `en.json`、開源正式大版發佈 | 避免提前鎖死 UI 文案 |
| **Phase 2B / 3** | 🔒 待硬體到貨 | **實體 HoloCubic Lua App ＋ 語音桌寵** | `holocubic/package/`（共用 `/ws/cubic` 五態）、Push-to-Talk STT、像素桌寵與音樂律動 | 維持鎖定 |

## 4. 檔案行數觀察名單（維持 <= 300 行紅線）
- `frontend/src/components/settings/GoogleSyncPanel.tsx`（296 行）
- 提醒：M13D 瘦身 `SemanticMemoryPanel.tsx` 與 `ProactiveCompanionPanel.tsx` 後，兩者行數將顯著大幅下降。