[English](../en/ai-models-setup.md) | [繁體中文](../zh-TW/ai-models-setup.md) · [← 返回首頁](../../../README.zh-TW.md)

# AI 模型中心、五角色路由、多模態與選配 Decision 閘門指南

W.A.S.A.T. 將**「AI 供應商連線池」**與**「業務模型角色」**徹底解耦。只需維護一份共用的供應商連線，即可在極簡的 5 列角色清單中自由指派模型——每一列右側皆對齊配置 **`📖` 白話手冊按鈕**與獨立 **`測試` 按鈕**。

---

## 1. 單一供應商連線池 ＋ 五角色模型分配中心

前往 **系統設定 → AI 供應商連線設定**：

1. **管理供應商連線（展開 `供應商連線與 API 金鑰管理` 折疊列）：**
   - 支援任何 **OpenAI 相容端點**（OpenAI、Gemini OpenAI 相容端點、DeepSeek、本機 **Ollama** `http://host.docker.internal:11434/v1`、或本機 **LiteLLM Proxy** `http://host.docker.internal:4000/v1`），亦支援選配原生 `litellm` SDK（`INSTALL_OPTIONAL=true`）。
   - **本機端點免金鑰放行：** 指向 `localhost`、`127.0.0.1`、`::1` 或 `host.docker.internal` 的本機端點留空 API Key 即可連線。
   - 點擊 **探測模型清單**（`GET {base_url}/models`）即可載入完整模型選單（不截斷），或直接匯入 LiteLLM YAML。

<!-- 📸 TODO Screenshot: ![AI 供應商連線與 API 金鑰管理折疊列](../images/guide-ai-provider-pool.png) -->

2. **為五個極簡角色列指派模型：**
   - **單一供應商模式（一般用戶推薦）：** 只需填 **1 組**供應商，即可在下拉選單中為五角色各自指定不同模型。
   - **跨廠混搭模式（進階玩家）：** 可新增第 **2 組**以上供應商（例如雲端負責 `Chat` ＋ 本機 Ollama 負責 `Embedding` 或 `Worker`）獨立分派。
   - 點擊任一角色列即可展開對應專屬功能（`Chat` 內含主動陪伴與在席健康、`Worker` 內含記憶維護、`Embedding` 內含語意索引、`Vision` 內含多模態開關、`Decision` 內含決策閘門）。
   - 每列右側對齊提供 **`📖`**（開啟該角色白話手冊 `role-*.md`）與 **`測試`**（獨立實測連線與延遲）。

| 角色 | 是否必填 | 白話手冊 | 職責與未指派時的退回行為 |
| :--- | :---: | :--- | :--- |
| **`Chat`（主對話）** | 必填 | [role-chat.md](role-chat.md) | 夥伴對話、工具呼叫，展開可調整主動陪伴與 20-20-20 護眼在席設定。 |
| **`Worker`（背景任務）** | 選配 | [role-worker.md](role-worker.md) | 主動提醒、月報、日記頁邊批註與夜間 L4 做夢。留空時平滑繼承 `Chat`。 |
| **`Embedding`（語意記憶）** | 選配 | [role-embedding.md](role-embedding.md) | L2 混合向量記憶（`POST {base_url}/embeddings`，`sqlite-vec` 或純 Python 餘弦）。未設定時維持關閉。 |
| **`Vision`（視覺多模態）** | 選配 | [role-vision.md](role-vision.md) | 圖片、貼圖、GIF 與掃描 PDF 辨識。留空時平滑繼承 `Chat`。 |
| **`Decision`（決策閘門）** | 選配 | [role-decision.md](role-decision.md) | Gate 1–4（10 域分流、安全遺忘鎖、桌前行程快取、2.5D 表情導演）。留空時完全略過、嚴格 Fail-Open。 |

<!-- 📸 TODO Screenshot: ![五角色模型路由分配列與右側小書與測試按鈕](../images/guide-ai-role-hub.png) -->

---

## 2. L2 語意向量記憶（Hybrid Search）

於 **系統設定 → AI 供應商連線設定** 展開 **`Embedding`** 角色列：

- **零 PyTorch 輕量設計：** 透過 `httpx` 直接呼叫標準 OpenAI 相容 `POST {base_url}/embeddings`（如 `text-embedding-3-small` 或本機 Ollama `nomic-embed-text`）。
- **雙引擎自動偵測：** 安裝選配套件（`INSTALL_OPTIONAL=true`）自動啟用 **`sqlite-vec`** C 加速；未安裝時無縫降級至內建**純 Python 餘弦引擎**，零報錯開箱可用。
- **印象化自動召回與時間衰減：** 開啟語意記憶即預設連動去標籤印象化 Top-K 自動召回、柔和時間衰減（`>= 0.78`）、RRF（`k=60`）混合排序，並全面落實 SHA-256 遺忘墓碑過濾。

---

## 3. 多模態 10 檔混傳與大型 PDF 自動拆批分讀

同時支援 **網頁聊天室**（選檔、拖曳、`Ctrl+V` 貼圖，單輪最高 **10 檔圖片／PDF 混傳**）與 **Discord `#chat`**（含原生貼圖、內建 GIF 與純傳圖免打字）；夥伴亦能於對話中主動回傳已存附件或貼圖。

- **方案 C 黃金混合視覺橋接：**
  - **獨立 `Vision` ＋ `Chat` 兩階段模式：** `Vision`（`tools=None` 確保高精準辨識）先產出結構化摘錄與 7 類標準分類（`receipt_invoice`、`schedule_poster`、`document_notes`、`screenshot_chat`、`photo_life`、`meme_sticker`、`other`），再交由 `Chat` 以完整人設操作工具。
  - **單一多模態模型直連（Fast Path）：** 單圖直接單輪完成，遇上游 HTTP `400` 自動降級兩階段。
- **大型 PDF 瀏覽器端自動拆批與動圖抽幀：**
  - 文字型 PDF 由 `pypdf` 抽字、掃描型 PDF 抽頁圖交由 `Vision`、動態 GIF / APNG / WebP 自動抽取非空白代表幀。
  - 瀏覽器端以 **`pdf-lib`** 自動將大型 PDF（`> 15 MB` 或 `> 20 頁`）拆成每批 **10 頁**（上限 10 批）分批送出並自動合併；正式版 Nginx 預設 `client_max_body_size 20M`。
- **30 天原檔清理與 `📌` 釘選保護：**
  - 原檔存於 `data/attachments/YYYY-MM/`（隔離於 Git／Docker 之外）。未釘選原檔滿 **30 天**自動清理並永久保留可檢索文字摘錄；點擊 **`📌`** 或口頭請夥伴釘選即可永久保存。

---

## 4. 選配 Decision 決策閘門（Gate 1–4、雙協議與 Fail-Open）

於 **系統設定 → AI 供應商連線設定** 展開 **`Decision`** 角色列。未指派模型或發生 `4.0 秒`逾時／異常時，所有閘門一律瞬間 **Fail-Open** 退回原生全工具流程，零影響、零中斷。

### 三種決策 API 協議模式

| 模式 | 適用場景 | 運作方式 |
| :--- | :--- | :--- |
| **`✨ 自動偵測`（推薦）** | 大多數使用者 | 依模型名稱是否含 `decision`、`nimble`、`systemone` 自動判定 `System One` 或 `OpenAI Chat JSON`，遇 `400`/`404` 自動回退切換。 |
| **`⚡ System One (/v1/systemone)`** | 原生 System One 決策模型 | 呼叫 `POST {base_url}/systemone` 平行送出 `noul` 與 `score` 問卷，**零輸出 Token**、極低延遲。 |
| **`💬 OpenAI Chat JSON`** | 通用輕量聊天模型（如 `gpt-4o-mini`、`qwen2.5`） | 透過標準 `/v1/chat/completions` 回傳精簡結構化 JSON。 |

### 四道決策閘門功能一覽

1. **Gate 1 — 10 域工具動態分流 ＋ 條件記憶召回 ＋ 即時讀空氣：** 從 **10 大工具域**（含 `web_search` 與 `send_sticker`）動態精簡工具（純閒聊省 **>93%** 工具 Token），並以 `<1ms` 活躍狀態硬鎖與常駐 `save_user_preference` 防止誤切。
2. **Gate 2 — 安全遺忘客觀確認鎖（`>= 0.90`）：** 禁止同輪偷跑遺忘，獨立驗證使用者明確無歧義同意後才放行不可逆清理。
3. **Gate 3 — 零阻塞語意桌前行程快取：** 永遠優先遵守 L1 黑白名單；未知灰色行程整場僅裁決 1 次並寫入 O(1) 記憶體快取（失敗附 10 分鐘冷卻）。
4. **Gate 4 — 2.5D 表情導演與情緒餘韻：** 驅動 `zeikar/iki` 2.5D 頭像的細微表情變化、動作循環與跨輪情緒延續。

<!-- 📸 TODO Screenshot: ![選配 Decision 決策閘門協議切換與追蹤面板](../images/guide-decision-gates.png) -->
