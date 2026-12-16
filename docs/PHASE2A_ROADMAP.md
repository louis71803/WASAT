# W.A.S.A.T. Phase 2A & 2.5 開發進度與演進路線圖

> **評估基準**：嚴格維持「**1 個 Milestone ＝ 1 個全新 OpenClaw 對話**」與「單檔 <= 300 行」紀律。  
> **最新進度**：`Phase 2A 全數完成（含 M11B 語意記憶，85/85 pytest 全過）→ 正式啟動 Phase 2.5（M13A）！`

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

## 2. Phase 2.5：活人感體驗、五層記憶演進與具身互動（新立項）

| 階段 | 狀態 | 對應項目 | 核心產出範圍（單一垂直切片） | 推薦模型 |
| :--- | :---: | :--- | :--- | :---: |
| **M13A** | 🚀 **下一站（執行中）** | **通道解耦、獨立通知中心、活人氣泡、每日共享主對話與修復** | ① 拆分 `discord/manager.py`（原 299 行）<br>② 修 `[MM/DD HH:MM]` 時間戳回音與 HoloCubic 過期舊行程（「天文社星趴」）<br>③ 獨立 `notifications/` 模組與履約統計（`done`/`dismissed`/`expired`）、Web 通知抽屜與 Toast 一鍵確認<br>④ Discord `#notify` 禁回話＋記帳卡搬家、`#chat` 專職自然對話＋自動核銷通知<br>⑤ 分段活人氣泡（`|||` 切分、Discord 逐則打字停頓、Web 堆疊渲染、設定開關）<br>⑥ Web/Discord 共享每日主對話（Docker 啟動＋04:00 換日線自動封存、2 小時防熬夜腰斬、新串初期自動帶入昨日前情提要） | `openclaw-coding` / `gemini-4-hydrogen` |
| **M13B** | 📋 待細化規劃 | **五層記憶、自動日誌/批註、L4 做夢覆盤、遺忘管線與隱式反饋** | SQLite 化 Soul/Memory/People/Policy、每日自動日誌草稿＋手寫頁邊批註、Discord Reaction 監聽與交互元資料、L4 夜間做夢動態調校溝通策略、兩階段安全遺忘管線（含防寫回墓碑） | `gemini-4-argon` / 主力寫碼 |
| **M13C** | ⏸️ 保留延後 | **微休息陪伴引擎 ＋ Cubic 具身互動** | 參考 Stretchly 節奏（或本機閒置心跳橋接）＋ HoloCubic `BREAK_COMPANION` 喝水/伸展互動狀態 | 待 M13B 後拍板 |
| **M14** | 📋 壓軸收尾 | **前端 `react-i18next` 多語系語料提取** | 等 Phase 2.5 所有 Web 頁面定型後一次抽離 `zh-TW.json` / `en.json` | 輕量/中階模型 |

## 3. 日後維護與 Phase 2B 預留提醒

1. **檔案行數觀察名單（維持 <= 300 行紅線）**：
   - `backend/app/channels/discord/manager.py`（299 行）→ **將於 M13A 第 0 步優先拆分減壓**。
   - `frontend/src/components/settings/GoogleSyncPanel.tsx`（296 行）→ 本輪不碰，日後若需修改請先拆檔。
2. **下一大階段（Phase 2B）預留提醒**：
   - 實體 HoloCubic（68×46mm, Lua + LVGL）硬體到貨後，直接對接已驗證完成的 `/ws/cubic` 四態協議即可無痛落地。