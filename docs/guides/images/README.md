# Visual Assets, Icons & Screenshots Map / 截圖與 Icon 補圖總地圖 (`docs/guides/images/`)

這份清單集中記錄 W.A.S.A.T. 全站 **Icon 品牌圖示位置**、**README 展示大圖**，以及 **操作指南步驟截圖**。所有尚未補圖的位置皆已在對應 Markdown 內埋好 HTML 註解預留位（`<!-- 📸 TODO ... -->` / `<!-- 🎨 TODO ... -->`），未放圖前於 GitHub 與網頁版 `GuideDocModal` 皆 **100% 不破圖**。

> **總計預留與現有圖片統計（共規劃 `27` 項）：**
> - ✅ **已就位資產／截圖**：`8` 項（品牌橫幅＋方徽 1 組 ＋ Firefly PAT 1 張 ＋ Discord Portal 6 張）
> - 📸 **待補 README 展示截圖**：`5` 張（雙胞胎展示 1 ＋ README 主展示圖 4）
> - 📸 **待補操作教學步驟截圖**：`14` 張（跨 6 份雙語設定指南）

---

## 1. Brand Icons & Visual Assets / Icon 與品牌視覺放置位置表

以下皆為經實地核對的專案真實路徑，日後替換品牌 Logo 或網站 Favicon 時可直接定位：

| 用途 | 檔案路徑 / 對應元件 | 建議尺寸與格式 | 目前狀態 / 備註 |
| :--- | :--- | :--- | :--- |
| **README 頂部專案橫幅與方徽** | `docs/guides/images/wasat-banner-{light,dark}.png` ＋ `wasat-logo.svg` | `1019×238` HiDPI 透明底 PNG（雙主題 `<picture>` `width="420"`）＋ `512×512` L8 純向量 SVG | ✅ 已就位 — L8 摺紙雙翼方徽＋M2 Georgia 12° 全鏡像字標（無副標緊裁版），已於 `README.md` 與 `README.zh-TW.md` 啟用 |
| **瀏覽器頁籤 Favicon** | `frontend/public/favicon.svg`（由 `frontend/index.html` 第 5 行引用） | L8 向量 SVG（`64×64` viewBox，頂端純實心暖金星確保 `16px` 銳利無雜點） | ✅ 已就位 — 已替換為 L8 摺紙雙翼方徽純淨獨立 SVG |
| **側邊欄品牌 Icon 與字標** | `frontend/src/components/common/WasatBrandMark.tsx` ＋ `frontend/src/components/layout/Sidebar.tsx` | `<WasatLogoIcon size={36} />`（L8）＋ `<WasatWordmark height={22} />`（M2 12° 鏡像） | ✅ 已就位 — 收合顯示 `36px` L8 方徽，展開並列 M2 雙主題自適應鏡像字標 |
| **無 2.5D 頭像時之預設徽章（Fallback）** | `frontend/src/components/common/CompanionAvatar.tsx`（第 75–81 行暖漸層 `Sparkles` 圓形徽章） | 圓形 SVG / PNG | 當未載入 `.iki` 模型或 WebGL 停用時顯示之暖光預設頭像 |
| **官方雙胞胎展示圖（Castor & Pollux）** | `docs/guides/images/twins-showcase.png` | `1200×630` 或 `1280×640` PNG/WebP | 📸 TODO — 建議放 Castor（姊姊）與 Pollux（妹妹）並排暖色展示圖，於 `README*.md` 取消註解啟用 |

---

## 2. README Homepage Showcase Screenshots / README 首頁展示截圖清單

| 狀態 | 檔名（放於 `docs/guides/images/`） | 建議尺寸與主題 | 建議裁切與構圖重點 | 對應引用檔案 |
| :---: | :--- | :--- | :--- | :--- |
| ✅ 已就位 | `wasat-banner-{light,dark}.png` ＋ `wasat-logo.svg` | `1019×238` HiDPI 透明底 PNG ＋ `512×512` SVG | L8 摺紙雙翼方徽 ＋ M2 Georgia 12° 鏡像字標（無副標緊裁版），透過 `<picture>` 隨 GitHub 深淺主題自動切換 | `README.md`, `README.zh-TW.md` |
| 📸 TODO | `readme-hero-dashboard.png` | `1440×900` 暖陽淺色主題 | 主視覺全螢幕：左側無界側邊欄（含 2.5D 頭像）＋ 單屏 Bento 財務總覽圖表 ＋ 乾淨示例帳目（務必遮蔽個人真實餘額） | `README.md`, `README.zh-TW.md` |
| 📸 TODO | `twins-showcase.png` | `1280×640` 暖色底 | 官方開源雙胞胎 Castor & Pollux 並排展示（可標註表情數與 CC BY-NC-SA 4.0） | `README.md`, `README.zh-TW.md` |
| 📸 TODO | `readme-chat-25d-avatar.png` | `1440×900` 暖陽或暖炭主題 | 極簡對話工作區：右側浮動 2.5D 頭像（帶番茄鐘細環更佳）＋ 工具回執膠囊 ＋ 分段氣泡 ＋ 仿 Discord 引用回覆卡片 | `README.md`, `README.zh-TW.md` |
| 📸 TODO | `readme-discord-bot.png` | `1200×760` Discord 深色／淺色 | 左側 `#chat` 展現分段氣泡＋貼圖互動，或 `#notify` 單行提醒與 Emoji Reaction 核銷（隱藏伺服器名與個人 ID） | `README.md`, `README.zh-TW.md` |
| 📸 TODO | `readme-settings-model-hub.png` | `1440×900` 暖陽主題 | 「系統設定 → AI 供應商連線設定」展示 5 列單行角色分配＋右側 `📖` 與 `測試` 按鈕（確保遮罩金鑰） | `README.md`, `README.zh-TW.md` |

---

## 3. Step-by-Step Guide Screenshots / 操作教學步驟截圖清單

### ✅ 已就位截圖（7 張，已在指南內正常顯示）

| 檔名 | 對應指南（`en/` & `zh-TW/`） | 內容 |
| :--- | :--- | :--- |
| `firefly-pat.png` | `firefly-setup.md` | Firefly III 建立 Personal Access Token 畫面 |
| `discord-Developer-Portal.png` | `discord-setup.md` | Discord Developer Portal 建立 New Application |
| `discord-install-link.png` | `discord-setup.md` | Installation 分頁將 Install Link 設為 `None` |
| `discord-intents.png` | `discord-setup.md` | 關閉 `Public Bot` 並開啟 `Message Content Intent` |
| `create-channels.png` | `discord-setup.md` | 私人伺服器建立 `#chat` 與 `#notify` 頻道 |
| `discord-oauth-url.png` | `discord-setup.md` | OAuth2 URL Generator（Scopes + `Guild Install` + Permissions） |
| `discord-copy-ids.png` | `discord-setup.md` | 開啟開發者模式並右鍵複製頻道／使用者 ID |

### 📸 待補操作步驟截圖（14 張，已埋入 HTML 註解預留位）

| 檔名（放於 `docs/guides/images/`） | 對應雙語指南（`en/` & `zh-TW/`） | 建議拍攝畫面與紅框標註重點 |
| :--- | :--- | :--- |
| `guide-ai-provider-pool.png` | `ai-models-setup.md` | 展開「供應商連線與 API 金鑰管理」折疊列，紅框標註 **Base URL**、**探測模型清單** 按鈕（金鑰維持遮罩） |
| `guide-ai-role-hub.png` | `ai-models-setup.md` | 5 列 AI 角色分配表，紅框標註右側對齊的 **`📖` 白話手冊鈕**與 **`測試`** 按鈕 |
| `guide-decision-gates.png` | `ai-models-setup.md` | 展開 `Decision` 角色列，拍出三種協議膠囊（`✨ 自動偵測` / `⚡ System One` / `💬 OpenAI Chat JSON`）與 Gate 開關 |
| `firefly-hitl-card.png` | `firefly-setup.md` | 網頁聊天室或 Discord 跳出的 **HITL 兩步驟確認記帳草稿卡**，紅框標註「確認入帳」與可編輯欄位 |
| `guide-discord-settings-panel.png` | `discord-setup.md` | 「外觀與外部設定 → Discord 機器人」折疊面板，標註 Allowed User ID、Notify/Chat Channel ID 與對話節奏控制（塗抹真實 ID） |
| `discord-notify-reaction.png` | `discord-setup.md` | Discord `#notify` 頻道單行提醒 `✨ **規則名**` 加上 `👍`／`✅` Emoji Reaction 核銷效果 |
| `guide-discord-chat-demo.png` | `discord-setup.md` | Discord `#chat` 分段氣泡、Reply 引用回覆、傳圖／貼圖互動範例 |
| `google-apis.png` | `google-oauth-setup.md` | Google Cloud Console 程式庫中啟用 **Google Calendar API** 與 **Google Tasks API** |
| `google-redirect-uris.png` | `google-oauth-setup.md` | GCP OAuth 憑證設定頁中填入 3 組 `localhost:{3000,5173,8000}/api/v1/integrations/google/callback` |
| `google-consent-production.png` | `google-oauth-setup.md` | GCP OAuth Consent Screen 將 Publishing Status 切換為 **In Production** 的按鈕位置 |
| `guide-presence-merged-panel.png` | `presence-setup.md` | 「AI 供應商連線設定 → 主對話 (`Chat`)」內的主動陪伴與在席健康合併面板（顯示綠燈在席徽章與 20-20-20 開關） |
| `presence-cubic-break.png` | `presence-setup.md` | Virtual HoloCubic 進入 `BREAK_COMPANION` 喝水／伸展倒數畫面（含 `HOME`/`RIGHT`/`LEFT` 提示） |
| `guide-web-radar-panel.png` | `web-radar-and-stickers.md` | 「外觀與外部設定 → 連網搜尋與新鮮事」面板（含搜尋模式選擇與 2 個折疊抽屜） |
| `guide-stickers-panel.png` | `web-radar-and-stickers.md` | 「外觀與外部設定 → 貼圖與梗圖互動」面板（含 EMA 頻率設定、線上 GIF 抽屜與「我的梗圖庫」） |

*(註：上表待補步驟截圖共 14 張，連同 5 張 README 展示截圖，總計待補 19 項、已就位 8 項，全目錄共規劃 27 項圖檔與品牌資產。)*

---

## 4. Two-Step Activation Guide / 2 步驟啟用教學

1. **放入圖片檔：** 將對應檔名的 `.png` 或 `.webp`（建議先模糊或遮罩真實 API Key、個人餘額與 Discord ID）直接放入 `docs/guides/images/` 目錄。
2. **移除 HTML 註解符號：** 開啟上表對應的 `.md` 檔案，將該處 `<!-- 📸 TODO Screenshot: ... -->`（或 `<!-- 🎨 TODO Brand Icon: ... -->`）外層的 `<!-- ... -->` 刪除、保留裡面的 Markdown 圖片語法即可立即在 **GitHub** 與 **網頁版 `GuideDocModal`** 同步顯示。

> 💡 **打包提醒：** 前端 Vite 外掛（`frontend/vite-plugins/guideDocs.ts`）僅會自動打包位於 **`docs/guides/images/`** 內的 `.png`/`.jpg`/`.jpeg`/`.webp`/`.gif` 圖檔供網頁版教學彈窗載入，請務必將所有教學截圖統一存放於本目錄下。
