[English](../en/ai-models-setup.md) | [繁體中文](../zh-TW/ai-models-setup.md) · [← 返回首頁](../../../README.zh-TW.md)

# AI 模型中心、五角色路由、多模態與選配 Decision 閘門指南

W.A.S.A.T. 將**「AI 供應商連線池」**與**「業務模型角色」**徹底解耦。您無需在不同功能設定頁重複填寫 Base URL 與 API Key，只需維護一份共用供應商連線池，即可自由為五個角色分配最合適的模型。

---

## 1. 單一供應商連線池 ＋ 五角色模型分配中心

進入 **設定（Settings）→ LLM 供應商連線池與五角色模型路由中心**：

1. **新增供應商連線：**
   - 支援任何 **OpenAI 相容端點**（OpenAI、Gemini OpenAI 相容端點、DeepSeek、本機 **Ollama** `http://host.docker.internal:11434/v1`、或本機 **LiteLLM Proxy** `http://host.docker.internal:4000/v1`），亦支援選配原生 `litellm` SDK 模式（建置時開啟 `INSTALL_OPTIONAL=true`）。
   - **本機端點免金鑰放行：** 指向 `localhost`、`127.0.0.1`、`::1` 或 `host.docker.internal` 的本機端點留空 API Key 即可正常連線。
   - 點擊 **探測模型清單**（`GET {base_url}/models`）即可載入完整模型選單（不截斷數量），亦可匯入 LiteLLM `config.yaml`。
2. **為五個角色指派模型：**
   - **單一供應商模式（一般用戶推薦）：** 只需填 **1 組**供應商（例如統一 API 代理、OpenAI 或 Ollama），就能直接為五個角色各自挑選不同模型。
   - **跨廠混搭模式（進階玩家）：** 可新增第 **2 組**以上供應商（例如雲端模型負責 `Chat` ＋ 本機 Ollama 負責 `Embedding` 或 `Worker`），各角色獨立切換互不干擾。
3. **單角色一鍵實測連線：**
   - 每個角色皆提供獨立的 **測試連線** 按鈕與延遲顯示（ms）：`Chat`、`Worker`、`Vision` 執行真實對話探測；`Embedding` 探測 `/embeddings` 並回報向量維度；`Decision` 依目前決策協議探測 `System One` 或 `Chat JSON`。

| 角色 | 是否必填 | 職責說明 | 未指派時的退回行為 |
| :--- | :---: | :--- | :--- |
| **`Chat`** | 必填 | 主對話人設回覆、工具呼叫（記帳、排程、習慣、日記、記憶）與每日共享主串互動。 | — |
| **`Worker`** | 選配 | 背景輕量任務：主動陪伴提醒、月度總結報表、日記頁邊批註、夜間 L4 做夢覆盤。 | 留空時平滑繼承 `Chat` 模型。 |
| **`Embedding`** | 選配 | L2 語意向量記憶索引與混合檢索（`POST {base_url}/embeddings`）。 | 未設定時維持關閉，不影響主功能。 |
| **`Vision`** | 選配 | 多模態圖片與掃描 PDF 閱讀（發票收據、海報課表、圖表與文件）。 | 留空時平滑繼承 `Chat` 模型。 |
| **`Decision`** | 選配 | 對話前置工具分流、安全遺忘確認鎖與未知行程語意桌前靜默。 | 留空時完全略過（零額外開銷、嚴格 Fail-Open）。 |

<!-- Screenshot: ![統一供應商連線池與五角色模型路由中心](../images/model-role-hub.png) -->

---

## 2. L2 語意向量記憶（Hybrid Search）

在 **設定 → 語意向量記憶** 面板中（端點直接讀取上方 **`Embedding`** 角色設定）：

- **零 PyTorch 輕量設計：** 透過 `httpx` 直接呼叫標準 OpenAI 相容 `POST {base_url}/embeddings`（相容雲端如 `text-embedding-3-small` 或本機 Ollama 如 `nomic-embed-text`）。
- **雙引擎自動偵測：** 若安裝選配套件（`INSTALL_OPTIONAL=true`）會自動啟用 C 語言加速之 **`sqlite-vec`**；未安裝時自動降級至內建**純 Python 餘弦相似度引擎**，開箱零報錯。
- **混合 RRF 檢索：** 結合 SQLite FTS5 全文檢索與向量餘弦相似度進行 Reciprocal Rank Fusion（`k=60`）排序，提供可開關的 **Top-K 自動語意召回**，且檢索與重建索引皆嚴格遵守安全遺忘 SHA-256 墓碑。

---

## 3. 多模態圖片與大型 PDF 閱讀（方案 C 黃金混合）

W.A.S.A.T. 同時支援於 **網頁聊天室**（選檔、拖曳、或 `Ctrl+V` 貼圖）及 **Discord `#chat`**（支援直接傳圖／PDF 免打字）上傳附件。

- **方案 C 黃金混合視覺橋接：**
  - **獨立 `Vision` ＋ `Chat` 兩階段模式：** 由 `Vision` 模型（以 `tools=None` 確保最高辨識精準度）先產出結構化文字摘錄並標註 6 類標準檔案分類（`receipt_invoice`、`schedule_poster`、`document_notes`、`screenshot_chat`、`photo_life`、`other`），再交由 `Chat` 主模型以完整人設呼叫工具完成記帳或建排程。
  - **單一多模態模型直連（Fast Path）：** 當 `Vision` 與 `Chat` 指向同一顆多模態模型且為單圖時直接單輪直讀；若上游 API 回報 HTTP `400`（不支援多模態＋工具並用）則自動無縫降級為兩階段模式。
- **前端大型 PDF 自動拆批分讀：**
  - 文字型 PDF 由後端 `pypdf` 直接抽字；掃描圖片型 PDF 則自動抽取頁圖交由 `Vision` 分批辨識。
  - 瀏覽器端透過輕量 **`pdf-lib`** 自動偵測大型 PDF（`> 15 MB` 或 `> 20 頁`）並拆分為每批 **10 頁**（上限 10 批）分批上傳，後端自動合併整份摘錄；正式版 Nginx 已預先設定 `client_max_body_size 20M`。
- **30 天原檔清理與 `📌` 永久釘選保護：**
  - 附件實體存於 `data/attachments/YYYY-MM/`（受 `.gitignore`／`.dockerignore` 隔離，絕不塞進 SQLite BLOB）。
  - 未釘選原檔滿 **30 天**後自動刪除實體檔案並永久保留 `extracted_text` 文字摘錄。點擊聊天氣泡上的 **`📌`** 或口頭請 Agent 釘選，即可永久保護重要單據與文件；每月月報亦會主動列出上月未釘選檔案供您確認。

<!-- Screenshot: ![網頁聊天室多模態附件預覽條與釘選保護](../images/multimodal-attachment-tray.png) -->

---

## 4. 選配 Decision 決策閘門（雙協議與 Fail-Open 保護）

在角色中心為 **`Decision`** 指派輕量模型後，即可於 **設定 → 選配 Decision 決策閘門** 獨立開啟三道閘門。本功能**完全可選**：未指派模型、網路異常或超過 `4.0 秒`硬逾時，一律瞬間 **Fail-Open** 退回既有全工具流程，零影響、零中斷。

### 三種決策 API 協議模式

| 模式 | 適用場景 | 運作方式 |
| :--- | :--- | :--- |
| **`✨ 自動偵測`（推薦）** | 大多數使用者 | 依模型名稱是否含 `decision`、`nimble`、`systemone` 自動判定 `System One` 或 `OpenAI Chat JSON`，探測／呼叫遇 `400`/`404` 時自動回退切換。 |
| **`⚡ System One (/v1/systemone)`** | 原生 System One 決策模型 | 呼叫 `POST {base_url}/systemone` 一次平行送出 `noul`（是非機率）與 `score` 問卷，**零輸出 Token**、極低延遲。 |
| **`💬 OpenAI Chat JSON`** | 通用輕量聊天模型（如 `gpt-4o-mini`、`qwen2.5`） | 透過標準 `/v1/chat/completions` 回傳極簡結構化 JSON 裁決結果。 |

### 三道決策閘門功能簡介

1. **Gate 1 — 對話前置工具分流 ＋ 條件記憶召回 ＋ 即時讀空氣：**
   - 依語意動態從 **9 大工具域**精簡注入本輪所需工具（純閒聊可省 **>93%** 工具 Schema Token，並略過不必要的 Firefly III 與 Embedding 請求）。
   - 搭配 **5 項 `<1ms` 活躍狀態硬鎖**（待確認記帳草稿、待執行遺忘計畫、近 6 小時待處理通知、番茄鐘／前輪工具黏著、本輪附件域）與常駐 `save_user_preference`，確保操作絕不被誤切。
   - 即時感測情緒能量（`stressed`、`tired_low`、`neutral`、`playful`），於疲憊或高壓時自動注入溫柔承接語氣提示。
2. **Gate 2 — 安全遺忘客觀確認鎖（`>= 0.90`）：**
   - 禁止同一輪偷跑執行遺忘，並針對對話中的不可逆遺忘確認語句獨立校驗是否明確無歧義（`confidence >= 0.90`）才放行（不影響網頁版安全遺忘精靈）。
3. **Gate 3 — 零阻塞語意桌前靜默快取：**
   - 永遠優先遵守 L1 外出／桌前關鍵字黑白名單；僅對未知的灰色進行中行程標題裁決一次並寫入記憶體快取（`core/schedule_verdict_cache.py`，失敗附 10 分鐘負快取冷卻），在席引擎僅做 O(1) 同步讀取、絕不阻塞。

<!-- Screenshot: ![選配 Decision 決策閘門協議切換與分流追蹤面板](../images/decision-gate-panel.png) -->
