# W.A.S.A.T. 開發進度與演進路線圖（邁向 `v0.19` 擬人化與 `v1.0.0`）

> **評估基準**：嚴格維持「**1 個 Milestone ＝ 1 個全新 AI 對話**」與「單檔 ≤ 300 行」紀律。  
> **目前版本**：**`v0.18.4`**（M15E 全系列：官方雙胞胎、穩定性總體檢、雙端引用回覆、對話／日記極簡重構與暖系日曆已全數上線；現在正式啟動 **`M15F-1` (`v0.19.0`) 擬人化第一步**！）

## 1. Phase 1 – M15E.4（已完成，`v0.18.4`）

| 階段 | 狀態 | 核心產出範圍 | 執行結果 |
| :--- | :---: | :--- | :---: |
| **M0 – M12.1 + M11B** | ✅ 完成 (`v0.6.1`) | 複式記帳、跨時區排程番茄鐘、習慣熱力圖、主動陪伴、Discord Bot、Google 雙向同步、日記月報、L2 語意向量記憶 | 已上線 |
| **M13A – M14B.1** | ✅ 完成 (`v0.13.1`) | 獨立通知中心、共享每日主串、活人氣泡、五層記憶與 L4 做夢、安全遺忘墓碑、宿主機在席 20-20-20 護眼、統一五角色模型中心、多模態圖片／PDF、三道 Decision 決策閘門與 System One 雙協議 | 已上線 |
| **M15A – M15D-2** | ✅ 完成 (`v0.17.1`) | 暖陽書房／暖炭咖啡雙主題與水彩點擊圓點波、無界側邊欄、`WarmInteractiveCard` / `WarmSelect`、總覽單屏 Bento 與整框彈窗、設定頁折疊重整與雙語教學彈窗、一鍵 `.bat`、`zeikar/iki` 2.5D 浮動舞台與 Gate 4 表情導演、夥伴發圖、單一 SQLite 多人格記憶分層與 L4 雙軌做夢 | 已上線 |
| **M15E – M15E.4** | ✅ 完成 (`v0.18.4`) | 官方雙胞胎 Castor & Pollux 接入與單次 Release (`assets-twins-v1`) 分發、28 表情與左右交替 `wink`/`wink_L`、L1 防串戲遷移與 1080p 超採樣抗鋸齒、全鏈路穩定性總體檢（`BreakCompanionToast`、SSE 逾時、Google Tasks 時間修復、Discord↔Web 同步）、雙端引用回覆、對話／日記極簡直白重構、暖系自研日曆選單與 L4 維運移往設定頁 | 已上線 |

## 2. 接下來排程（`v0.19` → `v1.0.0` → `v1.2.0`）

| 階段 | 狀態 | 對應項目 | 核心產出範圍 | 備註 |
| :--- | :---: | :--- | :--- | :--- |
| **M15F-1** | 🎯 **立即執行 (`v0.19.0`)** | **擬人化第一步：對話層止血與去報表感核心（純後端）** | ① 工具回傳「內心備忘」包裝 ＋ 歷史舊工具 JSON 單行壓縮（嚴守 `tool_calls` 成對協議）<br>② System Prompt 擬人化重構（修掉 `For casual chat` 漏洞、Anti-Slop 去公文腔、Castor/Pollux/通用工具後短氣泡 Few-Shot，100% 保留 HITL 安全護欄）<br>③ 對話時間差（`elapsed_delta`）自然感知注入<br>④ 零 DB 遷移之 `tool_receipts` 結構化回執事件契約鋪路 | 詳見 `docs/M15F_1_DEFORMAT_PROMPT.md` |
| **M15F-2** | ⏳ 緊接執行 (`v0.19.1`) | **擬人化第二步：互動節奏與視覺分工** | ① Web 聊天室輕量「工具回執膠囊（Tool Receipt Pill）」（解放文字核對壓力）<br>② Web 逐氣泡擬真浮現動畫 ＋ 確認 `\n\n` 備援切分對齊<br>③ Discord 輸入防抖與多訊息合併（2.5–3.5s 視窗，連發合併一輪）<br>④ Discord 非文字輕互動（`react_only` 純表情回應，串接 System One） | 緊接 M15F-1 落地 |
| **M15C-2** | ⏳ 待小貓圖檔就緒 | **邊框散步像素小貓精靈（Border Pet）** | 資料驅動載入 `frontend/public/assets/pets/{official,custom}/` 漫步、探頭、打盹與護眼伸懶腰 | 隨時可獨立插單 |
| **M16** | ⏳ 準備封版 (`v1.0.0`) | **雙語 README / Guides 同步 ＋ `react-i18next` 多語系** | 同步 `README.md`、`README.zh-TW.md` 與 `docs/guides/` 至最新實況，抽離全站多語系正式發佈 `v1.0.0` | 開源里程碑封版 |
| **v1.1.0** | 🗓️ 後續規劃 | **記憶印象化 ＋ Open-Loop 未完結事件與情緒餘韻** | 記憶注入去資料庫標籤化、Auto-Recall 時間衰減、Dreamer 跨模組近 7 天生活摘要、**Open-Loop 事後自然回訪**、簡化版離散情緒餘韻（棄用顯式 `<thought>` 與複雜 PAD） | 深化默契與生命感 |
| **v1.2.0** | 🗓️ 後續規劃 | **連網感知外掛 ＋ 貼圖／梗圖互動（Web & Discord）** | ① RSS ＋ 選配 Tavily/Brave/SearXNG（`--profile with-searxng`）＋ Gate 1 `web_search` 即時查證<br>② 去個資隱私護欄之興趣雷達 ＋ 編輯室守衛（$\ge 8$ 分）＋ 反報表單則分享 ＋ 回饋降溫閉環<br>③ **貼圖／梗圖傳送能力**：支援本機精選貼圖包與連網安全梗圖／反應圖檢索（附尺寸／版權／NSFW 防護，Web 與 Discord 雙端顯示） | 純外掛模組，零影響核心 |
| **Phase 2B / 3** | 🔒 待硬體或後續 | **實體 HoloCubic Lua App ＋ 雙胞胎拌嘴 ＋ 語音口型** | 實體 HoloCubic、P1 手動雙胞胎拌嘴編排器（見 `DUO_BANTER_ARCHITECTURE_DESIGN.md`）、Push-to-Talk 語音與 TTS 口型同步 | 選配硬體與趣味擴充 |