# W.A.S.A.T. Phase 2A / 2.5 / 2.6 開發進度與演進路線圖

> **評估基準**：嚴格維持「**1 個 Milestone ＝ 1 個全新 AI 對話**」與「單檔 ≤ 300 行」紀律。  
> **目前版本**：**`v0.15.2`**（M15B-3 設定頁精簡收斂、教學雙語彈窗、提醒待辦雙向聯動與一鍵 `.bat` 啟動器已完成，準備升級 **M15C-Iki 2.5D 角色引擎與 Decision 表情導演**！）

## 1. Phase 1 – M15B-3（已完成，`v0.15.2`）

| 階段 | 狀態 | 核心產出範圍 | 執行結果 |
| :--- | :---: | :--- | :---: |
| **M0 – M6** | ✅ 完成 (`v0.1.0`) | 基礎架構、Firefly III 多幣別 HITL 記帳、跨時區排程番茄鐘、Docker 打包 | 已上線 |
| **M7 – M12.1 + M11B** | ✅ 完成 (`v0.6.1`) | 習慣熱力圖、主動陪伴、Discord Bot、Google 雙向同步、日記、月報、L2 語意向量記憶 | 85/85 全過 |
| **M13A – M13D.1** | ✅ 完成 (`v0.11.1`) | 獨立通知中心、共享每日主串、活人氣泡、五層記憶與 L4 做夢、安全遺忘墓碑、宿主機在席 20-20-20 護眼、HoloCubic 五態、統一五角色模型中心與深度健檢加固 | 129/129 全過 |
| **M14A – M14B.1** | ✅ 完成 (`v0.13.1`) | 多模態圖片／PDF（方案 C、前端 `pdf-lib` 大檔拆批、6 類分類、30 天清理＋月報詢問）、三道 Decision 決策閘門（原生 System One `/v1/systemone` ＋ Chat JSON 自動雙協議、失敗冷卻負快取） | 144/144 全過 |
| **M15A – M15B-3** | ✅ 完成 (`v0.15.2`) | 暖陽書房／暖炭咖啡雙主題、水彩渲染點擊漣漪圓點波、無界可收合側邊欄、方案 3 `WarmInteractiveCard`、總覽單屏 Bento 與整框編輯彈窗、全域細捲軸與 `WarmSelect`、全站風格大統一、設定頁分類折疊精簡＋雙語教學彈窗、提醒待辦雙向聯動與一鍵 `.bat` 啟動器 | 實機驗收完成 |

## 2. 接下來排程

| 階段 | 狀態 | 對應項目 | 核心產出範圍 | 備註 |
| :--- | :---: | :--- | :--- | :--- |
| **M15C-Iki-1** | 🚀 **開工就緒 (`v0.16.0`)** | **`zeikar/iki` 2.5D 前端引擎 ＋ 單實例飛移說話舞台 ＋ 穩定/最新版切換** | ① 鎖定 `@ikijs/engine` / `@ikijs/format`（`0.60.0`）＋ 線上 `@latest` 預覽切換與自動退回<br>② 直放 `custom/megumin_final.iki` 自動掃描（略過舊 WebP 包）<br>③ 單一 WebGL2 畫布自側邊欄平滑飛移至聊天室左下角放大說話（移除重複頭像與氣泡機器人）<br>④ 2.5D 工作室（16 表情 / 10 動作 / 4 循環 / 5 漫畫 FX / 對嘴測試） | 見 `docs/M15C_IKI_1_PROMPT.md` |
| **M15C-Iki-2** | ⏳ 緊接 Round 1 (`v0.16.1`) | **Decision Gate 4 夥伴表情導演 ＋ 動態能力擴展** | ① `decision/avatar_director.py`（System One / Chat JSON / 啟發式三軌）<br>② 動態同步 `.iki` 能力清單給後端，未來加新表情零改碼自動解鎖<br>③ SSE `event: avatar_cue` ＋ 主動推播聯動即時演繹表情動作 | 見 `docs/M15C_IKI_ARCHITECTURE_PLAN.md` |
| **M15C-2** | ⏳ 待小貓圖檔就緒 | **邊框散步像素小貓精靈（Border Pet）** | 資料驅動載入 `frontend/public/assets/pets/{official,custom}/`，視窗／卡片邊框漫步、探頭、打盹與護眼伸懶腰 | 等小貓跑順後獨立接入 |
| **M16** | ⏳ 待 M15 定型 | **前端 `react-i18next` 多語系提取 & `v1.0.0`** | 介面定型後一次抽離 `zh-TW.json` / `en.json`，全站文案與開源說明最終打磨，發佈 `v1.0.0` | 最後一哩路 |
| **Phase 2B / 3** | 🔒 待硬體到貨 | **實體 HoloCubic Lua App ＋ 語音與半身桌寵** | `holocubic/package/`（共用 `/ws/cubic` 五態）、Push-to-Talk STT、TTS 口型同步對接 `IkiAvatarCanvas` | 硬體到貨後再啟動 |