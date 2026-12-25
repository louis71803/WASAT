# W.A.S.A.T. Phase 2A / 2.5 / 2.6 開發進度與演進路線圖

> **評估基準**：嚴格維持「**1 個 Milestone ＝ 1 個全新 AI 對話**」與「單檔 ≤ 300 行」紀律。  
> **目前版本**：**`v0.16.0`**（M15C-Iki-1 `zeikar/iki` 2.5D WebGL2 引擎、單實例跨縫浮動圓形頭像舞台、原生 `player.setView` 頭肩特寫與 2.5D 工作室已完成並實機驗收！）

## 1. Phase 1 – M15C-Iki-1（已完成，`v0.16.0`）

| 階段 | 狀態 | 核心產出範圍 | 執行結果 |
| :--- | :---: | :--- | :---: |
| **M0 – M6** | ✅ 完成 (`v0.1.0`) | 基礎架構、Firefly III 多幣別 HITL 記帳、跨時區排程番茄鐘、Docker 打包 | 已上線 |
| **M7 – M12.1 + M11B** | ✅ 完成 (`v0.6.1`) | 習慣熱力圖、主動陪伴、Discord Bot、Google 雙向同步、日記、月報、L2 語意向量記憶 | 85/85 全過 |
| **M13A – M13D.1** | ✅ 完成 (`v0.11.1`) | 獨立通知中心、共享每日主串、活人氣泡、五層記憶與 L4 做夢、安全遺忘墓碑、宿主機在席 20-20-20 護眼、HoloCubic 五態、統一五角色模型中心與深度健檢加固 | 129/129 全過 |
| **M14A – M14B.1** | ✅ 完成 (`v0.13.1`) | 多模態圖片／PDF（方案 C、前端 `pdf-lib` 大檔拆批、6 類分類、30 天清理＋月報詢問）、三道 Decision 決策閘門（原生 System One `/v1/systemone` ＋ Chat JSON 自動雙協議、失敗冷卻負快取） | 144/144 全過 |
| **M15A – M15B-3** | ✅ 完成 (`v0.15.2`) | 暖陽書房／暖炭咖啡雙主題、水彩渲染點擊漣漪圓點波、無界可收合側邊欄、方案 3 `WarmInteractiveCard`、總覽單屏 Bento 與整框編輯彈窗、全域細捲軸與 `WarmSelect`、全站風格大統一、設定頁分類折疊精簡＋雙語教學彈窗、提醒待辦雙向聯動與一鍵 `.bat` 啟動器 | 實機驗收完成 |
| **M15C-Iki-1 (+1.1)** | ✅ 完成 (`v0.16.0`) | 鎖定 `@ikijs/engine` / `@ikijs/format`（`0.60.0`）＋ 線上 `@latest` 雙軌切換、`custom/*.iki` 自動掃描、單一 WebGL2 跨縫浮動圓形頭像舞台（`player.setView` 頭肩特寫＋貼底氣泡）、清除重複頭像與雙鈴鐺、2.5D 工作室 | 實機驗收完成 |

## 2. 接下來排程

| 階段 | 狀態 | 對應項目 | 核心產出範圍 | 備註 |
| :--- | :---: | :--- | :--- | :--- |
| **M15C-Iki-2** | 🚀 **開工就緒 (`v0.16.1`)** | **Decision Gate 4 夥伴表情與動作導演 ＋ 動態能力無限擴展** | ① `decision/avatar_capabilities.py` ＋ `PUT /api/v1/decision/avatar-capabilities` 動態同步 `.iki` 能力清單（含選配 `.meta.json` 語意），未來新增任意表情零改碼自動解鎖<br>② `decision/avatar_director.py`（System One `/v1/systemone` ＋ OpenAI Chat JSON ＋ 零成本啟發式三軌自動降級）<br>③ 串接 `agent/loop.py` SSE `event: avatar_cue` 與主動提醒／通知即時演出 16 顏藝＋10 動作＋5 漫畫 FX<br>④ 設定頁 `DecisionGatePanel` 新增第 4 顆獨立開關與決策追蹤紀錄 | 見 `docs/M15C_IKI_2_PROMPT.md` |
| **M15C-Iki-3** | 🚀 **開工就緒 (`v0.16.2`)** | **夥伴主動回傳圖片附件 ＋ 對話頁左右收合純對話模式 ＋ 頭像極細番茄鐘綠環** | ① 新增 `send_attachment` 工具與 `message_attachment_refs` 關聯表，讓夥伴於 Web 氣泡與 Discord `#chat` 實際傳回先前上傳的收據／圖片／PDF<br>② 對話頁左右欄各自獨立收合（持久化），兩邊收起即呈純淨置中單對話框＋深色暖炭微調<br>③ 頭像圓框外緣極細 `2.5px` 鼠尾草綠 SVG 番茄鐘倒數環（隨時間減少、懸停顯示剩餘時間、清除原生雙重 `title` 提示框） | 見 `docs/M15C_IKI_3_CHAT_UX_PROMPT.md`（與 Iki-2 零衝突，順序可互換） |
| **M15C-2** | ⏳ 待小貓圖檔就緒 | **邊框散步像素小貓精靈（Border Pet）** | 資料驅動載入 `frontend/public/assets/pets/{official,custom}/`，視窗／卡片邊框漫步、探頭、打盹與護眼伸懶腰 | 等小貓跑順後獨立接入 |
| **M16** | ⏳ 待 M15 定型 | **前端 `react-i18next` 多語系提取 & `v1.0.0`** | 介面定型後一次抽離 `zh-TW.json` / `en.json`，全站文案與開源說明最終打磨，發佈 `v1.0.0` | 最後一哩路 |
| **Phase 2B / 3** | 🔒 待硬體到貨 | **實體 HoloCubic Lua App ＋ 語音與半身桌寵** | `holocubic/package/`（共用 `/ws/cubic` 五態）、Push-to-Talk STT、TTS 口型同步對接 `IkiAvatarCanvas` | 硬體到貨後再啟動 |