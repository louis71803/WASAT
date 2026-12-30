[English](../en/web-radar-and-stickers.md) | [繁體中文](../zh-TW/web-radar-and-stickers.md) · [← Back to README](../../../README.md)

# Safe Web Radar & Adaptive Stickers / Memes Guide

W.A.S.A.T. lets your companion verify fresh facts online, casually share articles that match your interests, and reply with expressive stickers or memes—while strictly isolating your financial ledger and calendar behind a three-layer prompt firewall.

---

## 1. Enable Safe Web Search (3 Zero-Barrier Tiers)

Open **Settings → Appearance & External Integrations → Web Search & Fresh News**:

| Tier | Mode | Setup Needed | Best For |
| :--- | :--- | :--- | :--- |
| **Lv.0** | **Free News (Standard RSS)** | Zero API key — toggle on and go | Quick headlines and zero-cost daily news verification. |
| **Lv.1** | **Tavily or Brave Search** | Free-tier API key (`<your-tavily-or-brave-key>`) | Broad web facts, tech docs, product lookup, and community threads. |
| **Lv.2** | **Custom RSS / Self-Hosted SearXNG** | Local URL (e.g., `http://host.docker.internal:8080`) or custom RSS feeds | Self-hosters running RSSHub or SearXNG with full privacy control. |

### How to Get a Free Lv.1 API Key (Optional)

- **Tavily:** Sign in at [tavily.com](https://tavily.com/), copy your free-tier API key, choose **Tavily** in W.A.S.A.T., paste the key (Fernet-encrypted in SQLite), and click **Test Connection**.
- **Brave Search:** Sign in at [brave.com/search/api](https://brave.com/search/api/), create a free-tier API token, select **Brave**, paste the key, and test.
- **Custom RSS Feeds:** Expand the collapsed **`Custom RSS Feeds`** drawer to add extra Atom/RSS URLs (supports RSSHub endpoints).

<!-- 📸 TODO Screenshot: ![W.A.S.A.T. Web Search and Interest Radar Panel](../images/guide-web-radar-panel.png) -->

---

## 2. Three-Layer Reverse Firewall (How Your Ledger & Calendar Stay Safe)

Whenever your companion reads untrusted web snippets or external pages, W.A.S.A.T. enforces three independent safety boundaries:

1. **Sanitized Nonce Sandbox:** Hidden HTML text, `<script>`/`<style>` blocks, and prompt-injection strings are stripped, and fetched content is wrapped inside a per-turn random cryptographic Nonce boundary so external web text can never hijack system instructions.
2. **Same-Turn 18 Write-Tool Hard Lock:** In any turn that executes `web_search` or reads external web content, **all 18 mutating/write tools** (accounting writes/updates, calendar edits/deletions, habit mutations, safe forget, etc.) are physically removed from the tool dispatcher—a malicious webpage can never trick the Agent into touching Firefly III or Google Calendar.
3. **SSRF & URL Exfiltration Allowlist:** Outbound requests block private LAN IP ranges, loopback metadata endpoints, and arbitrary user-data query exfiltration.

---

## 3. Dynamic Interest Radar & Opportunistic Sharing

Expand the collapsed **`Idle Sharing & Interest Seeds`** drawer inside **Web Search & Fresh News**:

- **Privacy-Safe Topic Seeds:** As you chat naturally, W.A.S.A.T. extracts generalized topic interests (never personal names, credentials, or financial details) and adjusts their weights over time. You can inspect, edit, or delete any topic transparently.
- **Editorial Gate (`>= 8/10`) & Weekly Cap:** During quiet moments (checked against your calendar and presence state), the companion only shares a single high-signal item that passes an editorial quality bar (`>= 8/10`), respecting your configurable weekly share cap (`0`–`50`, set `0` to disable proactive sharing).
- **30-Day Feedback Cooldown:** Positive reactions reinforce a topic; dismissing or giving negative feedback triggers a 30-day cooldown so you never get spammed with topics you dislike.

---

## 4. Adaptive Stickers & Memes

Open **Settings → Appearance & External Integrations → Stickers & Memes**:

### Three Isolated Local Tracks

1. **`official/`** — Bundled open-source stickers (if installed).
2. **`custom/`** — Your own personal sticker & meme folder at `frontend/public/assets/stickers/custom/` (excluded from Git via `.gitignore`, automatically included when you build your own local Docker image).
   - Supports `.webp`, `.png`, `.jpg`, `.jpeg`, and `.gif` without quality compression or content censorship.
   - **Auto-Tagging by Filename:** Separate keywords with `_`, `-`, or spaces—for example `shocked_cat.webp`, `laugh-hard.gif`, or `cheers_coffee.png`.
3. **`collected/`** — Automatically saves stickers and memes you send in Web Chat or Discord (classified as `meme_sticker` during vision intake with zero extra LLM cost) so your companion organically learns your meme vocabulary.

### Optional Online GIFs (GIPHY / Klipy) & Adaptive EMA Pacing

- Expand the collapsed **`Online GIF Service (GIPHY / Klipy)`** drawer if you want your companion to fetch online reaction GIFs:
  - Create a free API key at [developers.giphy.com](https://developers.giphy.com/) (or Klipy), paste it into W.A.S.A.T., select your preferred **3-tier content filter** (`off` / `medium` / `strict`), and click **Test Online GIF**.
- **Adaptive EMA Frequency:** Choose `off`, `low`, `auto` (default), or `high`. In `auto` mode, W.A.S.A.T. tracks an Exponential Moving Average (`EMA`) of how often you send stickers/memes and reacts to them, automatically matching your playful pace without over-spamming.
- **Inspect & Manage Library:** Expand the collapsed **`My Meme Library`** drawer to browse, search, or remove saved stickers anytime.

<!-- 📸 TODO Screenshot: ![W.A.S.A.T. Adaptive Stickers and Online GIF Panel](../images/guide-stickers-panel.png) -->
