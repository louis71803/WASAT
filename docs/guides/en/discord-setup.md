[English](../en/discord-setup.md) | [繁體中文](../zh-TW/discord-setup.md) · [← Back to README](../../../README.md)

# Discord Bot Integration Guide

Connect W.A.S.A.T. to a private Discord server so you can chat with your companion on mobile, confirm HITL accounting drafts with buttons, react with emojis for implicit memory feedback, and run zero-token slash commands anytime.

> **Out-of-the-Box Docker Support:** Lightweight `discord.py` is pre-installed in the default W.A.S.A.T. Docker image. You can configure, enable, or stop the Bot directly in **Settings** without rebuilding containers.

---

## 1. Create a Discord Application & Bot

1. Open the [Discord Developer Portal](https://discord.com/developers/applications) and click **New Application**.

![Discord Developer Portal](../images/discord-Developer-Portal.png)

2. Name your application (e.g., `WASAT Companion`), accept the terms, and click **Create**.
3. **Disable Default Install Link First (Required for Private Bots):**
   - In the left sidebar, open **Installation**.
   - Change **Install Link** from `Discord Provided Link` to **`None`** and click **Save Changes**.
   - *(If you skip this step, Discord will block you from disabling `Public Bot` in the next step with a validation error.)*
![Discord Installation Tab - Set Install Link to None](../images/discord-install-link.png)

4. **Configure Bot Token & Intents:**
   - Navigate to the **Bot** tab in the left sidebar.
   - *(Optional)* Set your Bot's display **Username** and **Icon** here (changing the name under *General Information* does not update the Bot's server username).
   - Click **Reset Token** (you may be prompted for your password or 2FA), then copy your **Bot Token** (`<your-bot-token>`) and store it safely. Never commit it to Git.
   - **Disable `Public Bot`** under **Authorization Flow** so nobody else can invite your personal assistant to other servers.
   - Scroll down to **Privileged Gateway Intents**, **ENABLE `Message Content Intent`**, and click **Save Changes**.

> ⚠️ **Mandatory Intent:** Without **`Message Content Intent`** enabled, the Bot can connect and appear online, but **cannot read text messages** in channels or DMs.

![Discord Message Content Intent and Public Bot Toggle](../images/discord-intents.png)

---

## 2. Invite the Bot to a Private Server

1. In Discord, click **`+` (Add a Server)** in the left sidebar to create a private server for yourself (recommended text channels: `#chat` and `#notify`).
   - *Why a server?* Discord does not allow bots to initiate DMs with users who do not share a server. Once the Bot joins your private server, you can use `#chat` / `#notify` or DM the Bot directly.

![Discord Create Channels](../images/create-channels.png)

2. Back in the Developer Portal, open **OAuth2 → URL Generator**:
   - **Scopes:** check `bot` and `applications.commands`.
   - **Integration Type:** select **`Guild Install`** (required so the Bot can join your server and send proactive alerts).
   - **Bot Permissions:** check `View Channels`, `Send Messages`, `Embed Links`, `Read Message History`, and `Add Reactions`.

![Discord OAuth2 URL Generator - Scopes, Guild Install, and Permissions](../images/discord-oauth-url.png)

3. Copy the **Generated URL** at the bottom, open it in your browser, select your private server, and click **Authorize**.
   - Your Bot will now appear in the server's member list. Showing as **Offline** is completely normal until W.A.S.A.T. connects in Step 4.

---

## 3. Get Your Allowed User ID & Channel IDs

W.A.S.A.T. enforces a **mandatory user allowlist**—every chat message, slash command, and interactive button checks the sender against `Allowed User ID`.

1. In Discord, open **User Settings (gear icon) → Advanced** and turn on **Developer Mode**.
2. Right-click your own username/avatar and click **Copy User ID** → `<your-discord-user-id>`.
3. Right-click your **`#notify` channel name** in the channel list → **Copy Channel ID** → `<your-notify-channel-id>`.
4. Right-click your **`#chat` channel name** in the channel list → **Copy Channel ID** → `<your-chat-channel-id>`.

> 💡 **Tip:** Make sure you right-click the **channel name** (`#notify` / `#chat`), not the circular server icon on the far left (which copies the Server ID instead).

![Discord Developer Mode and Copy Channel ID](../images/discord-copy-ids.png)

---

## 4. Configure in W.A.S.A.T. Settings

Open W.A.S.A.T. → **Settings → Appearance & External Integrations → Discord Bot**:

1. Paste your **Discord Bot Token** (encrypted with Fernet in SQLite; leave blank on future edits to keep the saved token).
2. Enter your **Allowed User ID** (required; comma-separated if authorizing multiple accounts).
3. Enter **Notify Channel ID** (optional; if left blank, notifications fall back to DMing the first allowed user).
4. Enter **Chat Channel ID** (optional; if left blank, the bot responds in DMs or when `@mentioned`).
5. Click **Save & Apply**, toggle **Enable Discord Bot** on, and click **Send Test Notify** to verify.
6. *(Optional)* Tune the **Discord Conversation Rhythm** controls (burst message debounce window & `react_only` emoji-only responses).

<!-- 📸 TODO Screenshot: ![W.A.S.A.T. Discord Bot Settings Panel](../images/guide-discord-settings-panel.png) -->

---

## 5. `#chat` vs. `#notify` Channel Separation & Shared Daily Thread

W.A.S.A.T. deliberately separates outbound alerts from natural conversation:

- **`#notify` (Pure Notifications, Emoji Ack & Confirmation Cards):**
  - **Single-Line Alerts:** Scheduled reminders, proactive check-ins, and monthly summaries are posted cleanly as single-line alerts (`✨ **Rule Name**`) while persona dialogue routes to `#chat`.
  - **Direct Emoji Reaction Ack:** React to any `#notify` message with a positive emoji (`👍`, `✅`, `👌`, etc.) to mark it **Done**, or a negative emoji (`❌`, `👎`, `⏭️`, etc.) to mark it **Dismissed**—instantly clearing HoloCubic back to `IDLE` and updating your 30-day fulfillment stats.
  - **HITL Draft Cards:** Accounting confirmation cards (with **Confirm / Cancel** buttons) are automatically routed to `#notify`.
  - **Strict Silence Rule:** The bot **never replies to chat messages sent in `#notify`**, keeping your notification feed clean and noise-free.

<!-- 📸 TODO Screenshot: ![Discord Single-Line Notification with Emoji Reaction Ack](../images/discord-notify-reaction.png) -->

- **`#chat` (Dedicated Natural Conversation, Multimodal & Stickers):**
  - Talk freely without `@mentioning` the bot.
  - **Direct Image, PDF, Native Sticker & Built-in GIF Intake:** Drop photos, PDFs, native Discord stickers, or Discord picker GIFs directly into `#chat` (even without typing text)—W.A.S.A.T. extracts non-blank animated frames for Vision, proposes accounting drafts/schedules, and can send saved images or stickers back to you.
  - **Reply Quotes, Burst Debounce & `react_only`:** Use Discord's native **Reply** to quote earlier messages with full context; rapid back-to-back messages are automatically debounced and merged before the companion replies; short acknowledgments can trigger natural **`react_only`** emoji-only reactions without noisy text clutter.
  - **Multi-Bubble Pacing:** Replies split naturally into 2–4 short messages with realistic `typing...` pacing (code blocks, lists, and tables are preserved intact).
  - **Implicit Emoji Reaction Feedback:** Reacting to the bot's chat messages with emojis logs lightweight signals (`interaction_signals`) used during nightly L4 dreaming consolidation and adaptive sticker EMA pacing.
  - **Natural Notification Ack:** Mentioning in `#chat` that you completed a reminder lets the Agent automatically mark the pending notification as done.

<!-- 📸 TODO Screenshot: ![Discord #chat Multi-Bubble, Reply Quote, and Sticker Demo](../images/guide-discord-chat-demo.png) -->
- **Web & Discord Shared Daily Main Thread:**
  - Web Chat and Discord share the same daily main thread (`channel="main"`).
  - At the **04:00 local logical day boundary** (with a 2-hour idle safeguard so late-night chats are never cut off), the previous thread archives automatically and recent context carries forward seamlessly into the new day.

---

## 6. Zero-Token Slash Commands (6 Built-in Commands)

All 6 slash commands execute directly against W.A.S.A.T. backend services with **zero LLM token cost** and strict allowlist enforcement:

| Command | Parameters | Description |
| :--- | :--- | :--- |
| `/help` | *(none)* | Show all slash commands and natural-language chat examples. |
| `/summary` | `range` (`today` \| `month`), `currency` (optional) | Display your Firefly III income/expense summary and top 4 spending categories. |
| `/habit` | `habit_name` (optional), `count` (default `1`) | List all daily/weekly habit progress, or fuzzy-match a habit name to check in immediately. |
| `/today` | *(none)* | View today's schedule items, pending todos, and uncompleted habits in one embed. |
| `/pomo` | `action` (`start` \| `pause` \| `resume` \| `stop` \| `status`), `task`, `minutes` | Control the Pomodoro focus timer and sync live countdown progress to HoloCubic. |
| `/new` | *(none)* | Archive the current shared conversation and start a fresh daily main thread (100% preserves L1 profile memory). |