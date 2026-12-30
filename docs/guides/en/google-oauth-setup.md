[English](../en/google-oauth-setup.md) | [繁體中文](../zh-TW/google-oauth-setup.md) · [← Back to README](../../../README.md)

# Google Calendar & Tasks OAuth Setup Guide

W.A.S.A.T. provides lightweight, pure-`httpx` **bidirectional incremental synchronization** between your local Timeline / Todos / Habits-with-deadlines and Google Calendar & Google Tasks—with zero third-party cloud relays.

---

## 1. Enable Required APIs in Google Cloud Console

1. Go to the [Google Cloud Console](https://console.cloud.google.com/) and create a new project (e.g., `WASAT-Personal`) or select an existing one.
2. Navigate to **APIs & Services → Library** and enable both:
   - **Google Calendar API**
   - **Google Tasks API**

<!-- 📸 TODO Screenshot: ![Enable Google Calendar and Tasks APIs](../images/google-apis.png) -->

---

## 2. Configure the OAuth Consent Screen

1. Open **APIs & Services → OAuth consent screen** (or **Google Auth Platform → Branding / Audience**).
2. Choose **External** as the User Type (required for personal `@gmail.com` accounts) and click **Create**.
3. Fill in the required basic fields:
   - **App name:** e.g., `W.A.S.A.T.`
   - **User support email:** `<your-google-email>`
   - **Developer contact information:** `<your-google-email>`
4. Under **Scopes** (Data Access), add the exact scopes used by W.A.S.A.T.:
   - `https://www.googleapis.com/auth/calendar.events`
   - `https://www.googleapis.com/auth/tasks`
   - `openid` and `email`
5. Under **Test users** (Audience), click **Add Users** and add `<your-google-email>`.
   *(While the app is in Testing status, only listed test users can authorize.)*

---

## 3. Create OAuth 2.0 Credentials & Add All 3 Redirect URIs

1. Navigate to **APIs & Services → Credentials** → **Create Credentials → OAuth client ID**.
2. Select **Application type: Web application** and give it a name (e.g., `WASAT Local`).
3. Under **Authorized redirect URIs**, add all **3** local callback URIs so both Production Docker and Local Dev work seamlessly:

```text
http://localhost:3000/api/v1/integrations/google/callback
http://localhost:5173/api/v1/integrations/google/callback
http://localhost:8000/api/v1/integrations/google/callback
```

| Redirect URI | Used When |
| :--- | :--- |
| `http://localhost:3000/api/v1/integrations/google/callback` | Production Docker Compose (Nginx frontend on port `3000`) |
| `http://localhost:5173/api/v1/integrations/google/callback` | Local frontend dev server (`pnpm dev` on port `5173`) |
| `http://localhost:8000/api/v1/integrations/google/callback` | Direct FastAPI backend access (`uvicorn` on port `8000`) |

<!-- 📸 TODO Screenshot: ![Google OAuth Authorized Redirect URIs](../images/google-redirect-uris.png) -->

4. Click **Create**, then copy the generated **Client ID** (`<your-google-client-id>`) and **Client Secret** (`<your-google-client-secret>`).

---

## 4. Connect Inside W.A.S.A.T. Settings

1. Open W.A.S.A.T. → **Settings → Appearance & External Integrations → Google Calendar & Tasks**.
2. Paste your **OAuth Client ID** and **OAuth Client Secret** (encrypted via Fernet in SQLite; masked values are protected from accidental overwrite on future saves).
3. Keep the defaults (`Calendar ID: primary`, `Task List ID: @default`) or enter a custom secondary calendar/tasklist ID.
4. Click **Save** and then click **Connect Google Account**.
5. Approve the requested permissions on Google's consent screen. W.A.S.A.T. validates the CSRF `state` token, exchanges the authorization code for encrypted tokens, and returns cleanly via HTTP `302` redirect to `/settings`.

---

## 5. How Bidirectional Incremental Sync Works

- **What Syncs Where:**
  - **Schedules (`schedule`)** ↔ **Google Calendar**
  - **Todos (`todo`), Reminders (`reminder`), and Habits with an `end_date`** ↔ **Google Tasks**
- **Full Agent Schedule & Task Control:** You can ask W.A.S.A.T. in Web Chat or Discord to query, create, reschedule, complete, or delete events and tasks (`list_schedules`, `update_schedule`, `complete_schedule`, `delete_schedule`)—or even upload an event poster image—and every change syncs automatically to Google Calendar & Google Tasks.
- **Instant Push (EventBus):** Creating, updating, completing, or deleting an item in W.A.S.A.T. (via Web UI, Agent tools, or Discord) publishes a domain event that pushes updates asynchronously to Google.
- **Incremental Pull (APScheduler):** Runs automatically every `10` minutes by default (configurable between `5` and `60` minutes in Settings) or on demand via **Sync Now**:
  - **Google Calendar:** Uses `syncToken` incremental polling (with automatic HTTP `410 Gone` full-resync recovery).
  - **Google Tasks:** Uses `updatedMin` polling (including completed and deleted items).
  - **Anti-Loop Guarantee:** Pull writes compare `etag` values and call local services with `emit_event=False`, guaranteeing zero infinite push-pull loops.

---

## 6. Prevent 7-Day Token Expiry (Switch to Production Mode)

> ⚠️ **Important for Long-Term Self-Hosting:** When a GCP OAuth app remains in **Testing** status, Google automatically revokes **Refresh Tokens after 7 days**, forcing you to click **Connect Google Account** again every week.

To keep your personal W.A.S.A.T. connected indefinitely without weekly expiry:

1. In Google Cloud Console, go to **OAuth consent screen** (or **Google Auth Platform → Audience**).
2. Click **Publish App** to change Publishing status from **Testing** to **In Production**.
3. You do **not** need to submit for Google's public app verification when using it purely for yourself: during your one-time sign-in, Google will show an *"App isn't verified"* warning—click **Advanced → Go to W.A.S.A.T. (unsafe)** to authorize your own OAuth client.

<!-- 📸 TODO Screenshot: ![Switch GCP OAuth Consent Screen to In Production](../images/google-consent-production.png) -->

4. Return to W.A.S.A.T. **Settings**, click **Disconnect** (your Client ID/Secret remain saved), and click **Connect Google Account** once more to issue a long-lived Refresh Token.
