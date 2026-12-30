[English](../en/discord-setup.md) | [繁體中文](../zh-TW/discord-setup.md) · [← 返回首頁](../../../README.zh-TW.md)

# Discord Bot 整合指南

將 W.A.S.A.T. 接入私人 Discord 伺服器，隨時透過手機與生活夥伴聊天、以按鈕完成 HITL 兩階段確認記帳、用 Emoji Reaction 給予隱式記憶反饋，並執行 6 顆零 Token 快捷斜線指令。

> **Docker 開箱即用：** 輕量 `discord.py` 已內建於預設 Docker 映像檔中，隨時可直接於網頁 **設定（Settings）** 填入憑證並即時啟停 Bot，無需重新建置容器。

---

## 1. 在 Discord Developer Portal 建立應用程式與 Bot

1. 前往 [Discord Developer Portal](https://discord.com/developers/applications) 並點擊右上角 **New Application**。

![Discord Developer Portal](../images/discord-Developer-Portal.png)

2. 命名您的應用程式（例如 `WASAT Companion`），勾選條款後按 **Create**。
3. **先關閉預設安裝連結（私人機器人必做步驟）：**
   - 點選左側選單的 **安裝（Installation）**。
   - 將 **安裝連結（Install Link）** 從預設的 `Discord 提供的連結` 改為 **`無（None）`**，並點擊底部的 **儲存變更（Save Changes）**。
   - *（若跳過此步驟，下一步在「機器人」分頁關閉 `公開機器人` 時會觸發驗證錯誤而被擋下。）*

![Discord 安裝分頁將安裝連結設為無](../images/discord-install-link.png)

4. **取得 Bot Token 與設定權限意圖：**
   - 切換至左側選單的 **機器人（Bot）** 分頁。
   - *（選配）* 若要修改 Bot 在伺服器顯示的名稱或頭像，請在此頁面的 **使用者名稱（Username）** 修改（更改「一般資訊」的應用程式名稱不會同步修改伺服器內的機器人名稱）。
   - 點擊 **重設 Token（Reset Token）**（可能需要輸入密碼或 2FA 驗證碼），立刻複製產出的 **Bot Token**（`<your-bot-token>`）並妥善保管，切勿提交進 Git。
   - 在 **授權流程（Authorization Flow）** 區塊**關閉 `公開機器人（Public Bot）`**，避免其他人將您的私人助理邀請至外部伺服器。
   - 向下捲動至 **Privileged Gateway Intents**，**務必開啟 `Message Content Intent（訊息內容意圖）`**，最後點擊底部的 **儲存變更（Save Changes）**。

> ⚠️ **關鍵權限提醒：** 若未開啟 **`Message Content Intent`**，Bot 雖然能顯示上線，但**無法讀取頻道與私訊中的文字內容**。

![Discord 開啟 Message Content Intent 與關閉 Public Bot](../images/discord-intents.png)

---

## 2. 邀請 Bot 加入私人伺服器

1. 在 Discord 最左側欄點擊 **`+`（新增伺服器）** 建立一個僅供自己使用的私人伺服器（建議手動建立 `#chat` 與 `#notify` 兩個文字頻道）。
   - *為什麼需要伺服器？* Discord 規定 Bot 不能對「沒有共同伺服器」的帳號主動發起私訊（DM）；加入私人伺服器後，您除了能用頻道分流管理，也能直接點 Bot 頭像開啟一對一私訊對話。

![Discord Create Channels](../images/create-channels.png)

2. 回到 Developer Portal，打開左側 **OAuth2 → URL 產生器（URL Generator）**：
   - **範圍（Scopes）：** 勾選 `bot` 與 `applications.commands`。
   - **整合類型（Integration Type）：** 選擇 **`伺服器安裝（Guild Install）`**（必選，才能讓 Bot 加入伺服器並主動推播提醒）。
   - **機器人權限（Bot Permissions）：** 勾選 `檢視頻道（View Channels）`、`傳送訊息（Send Messages）`、`嵌入連結（Embed Links）`、`讀取訊息歷史記錄（Read Message History）` 與 `新增反應（Add Reactions）`。

![Discord OAuth2 URL 產生器設定範圍、伺服器安裝與權限](../images/discord-oauth-url.png)

3. 複製頁面最下方的 **產生的 URL（Generated URL）**，於瀏覽器開啟並選擇您的私人伺服器按下 **授權**。
   - 完成後即可在伺服器右側成員列表看到 Bot（此時顯示**離線**為正常現象，待步驟 4 於 W.A.S.A.T. 啟用連線後即會亮綠燈）。

---

## 3. 取得必填安全白名單（Allowed User ID）與頻道 ID

W.A.S.A.T. 強制執行**使用者白名單守衛**——所有對話、斜線指令與互動確認按鈕皆會比對發送者是否位於 `Allowed User ID` 內。

1. 打開 Discord 左下角齒輪 **使用者設定 → 進階（Advanced）**，開啟 **開發者模式（Developer Mode）**。
2. 對自己的頭像／名稱點右鍵 → **複製使用者 ID（Copy User ID）** → 取得 `<your-discord-user-id>`。
3. 對左側頻道列表的 **`#notify` 頻道名稱**點右鍵 → **複製頻道 ID（Copy Channel ID）** → 取得 `<your-notify-channel-id>`。
4. 對左側頻道列表的 **`#chat` 頻道名稱**點右鍵 → **複製頻道 ID（Copy Channel ID）** → 取得 `<your-chat-channel-id>`。

> 💡 **小提醒：** 請務必對左側的**文字頻道名稱**（`#notify`、`#chat`）按右鍵，而非最左邊的圓形伺服器圖示（點到伺服器圖示會複製成伺服器 ID）。

![Discord 開啟開發者模式與複製頻道 ID](../images/discord-copy-ids.png)

---

## 4. 在 W.A.S.A.T. 設定頁完成綁定

前往 W.A.S.A.T. → **系統設定 → 外觀與外部設定 → Discord 機器人**：

1. 貼上 **Discord Bot Token**（後端以 Fernet 加密存放於 SQLite；日後更新其他欄位時留空即保留原 Token）。
2. 填入 **Allowed User ID**（必填安全白名單，授權多組帳號時以逗號分隔）。
3. 填入 **Notify Channel ID**（選填；若留空則預設以私訊 DM 推播給白名單第一位使用者）。
4. 填入 **Chat Channel ID**（選填；若留空則僅於私訊 DM 或頻道內 `@Bot` 時觸發對話）。
5. 點擊 **儲存並套用**，勾選 **啟用 Discord Bot**，再按 **發送測試推播** 確認通知正常送達。
6. *（選配）* 依個人習慣調整 **Discord 對話節奏控制**（連發防抖合併秒數與 `react_only` 純表情輕互動開關）。

<!-- 📸 TODO Screenshot: ![W.A.S.A.T. Discord 機器人設定面板](../images/guide-discord-settings-panel.png) -->

---

## 5. `#chat` 與 `#notify` 頻道分流與共享每日主對話

W.A.S.A.T. 刻意將「系統推播／確認卡」與「日常聊天」分流，確保版面清爽不互相干擾：

- **`#notify`（純單行通知、Emoji 核銷與記帳確認卡專用）：**
  - **單行純通知：** 排程到點提醒、主動關懷與月報摘要會以極簡單行格式（`✨ **規則名**`）推送至 `#notify`，而人設對話內容則自然分流至 `#chat`。
  - **Emoji Reaction 直接核銷：** 對 `#notify` 訊息按正向表情（如 `👍`、`✅`、`👌`）即標記為 **已完成（`done`）**，按否定表情（如 `❌`、`👎`、`⏭️`）即標記為 **已略過（`dismissed`）**，同步讓 HoloCubic 歸位回 `IDLE` 並計入 30 天履約統計。
  - **HITL 記帳確認卡：** 記帳草稿確認按鈕卡（**確認入帳 / 取消**）會自動導流至 `#notify`。
  - **嚴格靜默原則：** Bot 在 `#notify` 頻道**絕不監聽或回覆一般聊天訊息**，保持通知紀錄乾淨俐落。

<!-- 📸 TODO Screenshot: ![Discord #notify 單行通知與 Emoji Reaction 直接核銷](../images/discord-notify-reaction.png) -->

- **`#chat`（免 `@Bot` 真人感對話、多模態附件與鬥圖互動）：**
  - 直接打字即可自然對話，不需每次 `@提及` Bot。
  - **圖片、PDF、原生貼圖與內建 GIF 視覺辨識：** 在 `#chat` 直接拍發票、傳海報、丟 PDF、傳送 Discord 原生貼圖或內建 GIF（皆支援純傳圖免打字），系統會自動抽取非空白動圖幀交由視覺辨識，夥伴亦能主動回傳已存原圖或貼圖。
  - **Reply 引用回覆、連發防抖合併與 `react_only`：** 直接對歷史訊息按 Discord **回覆（Reply）** 即自動帶入引用脈絡；短時間連發多句會防抖合併後再自然回覆；簡短回應可觸發 **`react_only`** 純按表情輕互動不硬湊廢話。
  - **分段活人氣泡：** 回覆會自然切分為 2–4 則短氣泡並搭配真實 `輸入中...` 節奏送出（程式碼區塊、清單與表格皆受安全保護不切碎）。
  - **Emoji Reaction 隱式反饋：** 對 Bot 的聊天訊息點擊表情符號反應時，系統會記錄輕量互動訊號（`interaction_signals`），供夜間 L4 做夢覆盤與貼圖 EMA 自適應節奏微調。
  - **自然語句自動核銷通知：** 在 `#chat` 自然提到剛完成某項提醒（例如「剛喝完水了」），Agent 可自動將待處理通知標記為已完成。

<!-- 📸 TODO Screenshot: ![Discord #chat 分段氣泡、引用回覆與貼圖互動展示](../images/guide-discord-chat-demo.png) -->
- **Web / Discord 共享每日主對話：**
  - 網頁聊天室與 Discord 預設共用同一串每日主對話（`channel="main"`）。
  - 系統以**當地時間 04:00 邏輯換日線**（附 2 小時靜置保護避免熬夜聊到一半斷串）自動封存前一日對話，並在新的一天初期自動帶入昨日前情提要，畫面清爽又不斷片。

---

## 6. 零 Token 斜線指令一覽（全部 6 顆內建指令）

以下 6 顆 Slash Commands 直接呼叫後端服務，**完全不消耗任何 LLM Token**，且皆受白名單保護：

| 指令 | 參數 | 功能說明 |
| :--- | :--- | :--- |
| `/help` | *(無)* | 查看所有斜線指令與自然語言對話範例教學。 |
| `/summary` | `range`（`today` \| `month`）、`currency`（選填） | 查看今日或本月 Firefly III 收支摘要與前 4 大支出分類。 |
| `/habit` | `habit_name`（選填）、`count`（預設 `1`） | 列出今日與本週習慣進度，或模糊比對習慣名稱立即打卡。 |
| `/today` | *(無)* | 以單一卡片檢視今日行程、待辦事項與尚未打卡的習慣。 |
| `/pomo` | `action`（`start` \| `pause` \| `resume` \| `stop` \| `status`）、`task`、`minutes` | 控制番茄鐘專注計時並即時透過 EventBus 同步至 HoloCubic 終端。 |
| `/new` | *(無)* | 封存目前共享對話並開啟全新 Web / Discord 主對話串（100% 保留 L1 長期畫像記憶）。 |