[English](../en/google-oauth-setup.md) | [繁體中文](../zh-TW/google-oauth-setup.md) · [← 返回首頁](../../../README.zh-TW.md)

# Google Calendar & Tasks OAuth 整合指南

W.A.S.A.T. 採用純 `httpx` 非同步實作，讓您的本地時間線、待辦事項與帶截止日習慣直接與 Google Calendar 及 Google Tasks 進行**雙向增量同步**，完全不經由任何第三方雲端中繼服務。

---

## 1. 於 Google Cloud Console 啟用所需 API

1. 前往 [Google Cloud Console](https://console.cloud.google.com/)，建立新專案（例如 `WASAT-Personal`）或選擇既有專案。
2. 進入 **APIs & Services（API 和服務）→ Library（程式庫）**，分別搜尋並啟用：
   - **Google Calendar API**
   - **Google Tasks API**

<!-- 📸 TODO Screenshot: ![啟用 Google Calendar API 與 Google Tasks API](../images/google-apis.png) -->

---

## 2. 設定 OAuth 同意畫面（OAuth Consent Screen）

1. 進入 **APIs & Services → OAuth consent screen**（新版介面位於 **Google Auth Platform → Branding / Audience**）。
2. User Type 選擇 **External（外部）**（個人 `@gmail.com` 帳號必選）並點擊建立。
3. 填寫基本必填欄位：
   - **App name（應用程式名稱）：** 例如 `W.A.S.A.T.`
   - **User support email：** `<your-google-email>`
   - **Developer contact information：** `<your-google-email>`
4. 在 **Scopes（資料存取範圍）** 加入 W.A.S.A.T. 使用的權限：
   - `https://www.googleapis.com/auth/calendar.events`
   - `https://www.googleapis.com/auth/tasks`
   - `openid` 與 `email`
5. 在 **Test users（測試使用者 / Audience）** 點擊 **Add Users**，加入您的 `<your-google-email>`。
   *(在 Testing 測試模式下，僅有列在測試清單中的帳號可通過授權。)*

---

## 3. 建立 OAuth 2.0 憑證並加入 3 組 Redirect URI

1. 進入 **APIs & Services → Credentials（憑證）** → **Create Credentials → OAuth client ID**。
2. **Application type** 選擇 **Web application（網頁應用程式）**，命名為例如 `WASAT Local`。
3. 在 **Authorized redirect URIs（已授權的重新導向 URI）** 中，一次新增以下 **3 組**本機回呼網址，讓正式 Docker 與開發環境皆可無縫授權：

```text
http://localhost:3000/api/v1/integrations/google/callback
http://localhost:5173/api/v1/integrations/google/callback
http://localhost:8000/api/v1/integrations/google/callback
```

| Redirect URI | 對應環境 |
| :--- | :--- |
| `http://localhost:3000/api/v1/integrations/google/callback` | 正式版 Docker Compose（Nginx 前端入口 Port `3000`） |
| `http://localhost:5173/api/v1/integrations/google/callback` | 本地前端開發伺服器（`pnpm dev` Port `5173`） |
| `http://localhost:8000/api/v1/integrations/google/callback` | 直接存取 FastAPI 後端（`uvicorn` Port `8000`） |

<!-- 📸 TODO Screenshot: ![設定 3 組 Google OAuth Authorized Redirect URIs](../images/google-redirect-uris.png) -->

4. 點擊 **Create**，複製產生的 **Client ID**（`<your-google-client-id>`）與 **Client Secret**（`<your-google-client-secret>`）。

---

## 4. 在 W.A.S.A.T. 設定頁完成連結授權

1. 開啟 W.A.S.A.T. → **系統設定 → 外觀與外部設定 → Google 日曆與待辦**。
2. 填入 **OAuth Client ID** 與 **OAuth Client Secret**（後端以 Fernet 加密儲存於 SQLite，並內建遮罩防覆寫保護）。
3. 保持預設值（`Calendar ID: primary`、`Task List ID: @default`）或指定您想同步的次要日曆／工作清單 ID。
4. 點擊 **儲存** 後，再點擊 **連結 Google 帳號**。
5. 於 Google 授權頁面核准權限後，後端會校驗 CSRF `state`、換取並加密儲存 Token，並以 HTTP `302` 乾淨導回 `/settings` 頁面。

---

## 5. 雙向增量同步與防迴圈機制

- **對應規則：**
  - **行程（`schedule`）** ↔ **Google Calendar**
  - **待辦（`todo`）、提醒（`reminder`）與設有截止日（`end_date`）之習慣** ↔ **Google Tasks**
- **Agent 全控排程與任務：** 您可直接於網頁或 Discord 對話中請 Agent 查詢、新增、改時間、勾選完成或刪除行程與待辦（`list_schedules`、`update_schedule`、`complete_schedule`、`delete_schedule`），甚至上傳海報／課表自動建檔，所有異動皆即時同步至 Google Calendar & Tasks。
- **即時推送（EventBus）：** 無論透過網頁介面、Agent 工具或 Discord 新增、修改、勾選完成或刪除項目，皆會經由內部事件匯流排非同步推送至 Google。
- **定期增量拉取（APScheduler）：** 預設每 `10` 分鐘自動拉取手機端或其他裝置的異動（可於設定頁調整 `5`–`60` 分鐘），亦可隨時按 **立即同步**：
  - **Google Calendar：** 使用 `syncToken` 進行增量拉取（遇到 HTTP `410 Gone` 時自動安全重置並完整重同步）。
  - **Google Tasks：** 使用 `updatedMin` 拉取異動（完整涵蓋已完成與已刪除任務）。
  - **零迴圈保證：** 拉取寫入本地資料庫前會比對 `etag` 並以 `emit_event=False` 呼叫本地服務，徹底杜絕「拉回 → 再推送」的無限同步迴圈。

---

## 6. 切換 Production 模式防止 7 天過期提醒

> ⚠️ **長期自用必看：** 當 GCP OAuth 應用程式處於 **Testing（測試中）** 狀態時，Google 會在 **7 天後自動讓 Refresh Token 過期失效**，導致每週都必須重新授權連結。

若希望個人自架的 W.A.S.A.T. 長期穩定保持連線：

1. 回到 Google Cloud Console 的 **OAuth consent screen**（或 **Google Auth Platform → Audience**）。
2. 點擊 **Publish App（發佈應用程式）**，將發佈狀態由 **Testing** 切換為 **In Production（正式版）**。
3. 僅供個人自用時**無需送交 Google 公開應用程式審查**：重新登入授權時若出現「這個應用程式未經 Google 驗證」提示，點選 **進階（Advanced）→ 前往 W.A.S.A.T.（不安全）** 放行您自己建立的憑證即可。

<!-- 📸 TODO Screenshot: ![將 GCP OAuth Consent Screen 切換為 In Production](../images/google-consent-production.png) -->

4. 回到 W.A.S.A.T. **設定頁**，先點擊 **中斷連結**（系統會保留您的 Client ID / Secret），再點擊 **連結 Google 帳號** 重新授權一次，即可取得不會在 7 天過期的長效 Refresh Token。
