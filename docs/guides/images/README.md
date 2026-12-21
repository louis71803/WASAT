# Guide Screenshots (`docs/guides/images/`)

This directory stores visual screenshots referenced by both the English (`../en/`) and Traditional Chinese (`../zh-TW/`) setup guides.

## Naming Convention

Use lowercase kebab-case filenames prefixed by the integration topic:

- **AI Models & Decision Gate (`ai-models-setup.md`)**
  - `model-role-hub.png` — Unified provider pool & 5-role model routing hub
  - `multimodal-attachment-tray.png` — Web chat image/PDF attachment tray & `📌` pin toggle
  - `decision-gate-panel.png` — Optional Decision Gate protocol selector & Gate 1/2/3 switches
- **Firefly III (`firefly-setup.md`)**
  - `firefly-pat.png` — Creating a Personal Access Token in Firefly III
  - `firefly-hitl-card.png` — W.A.S.A.T. two-step HITL accounting confirmation card
- **Discord Bot (`discord-setup.md`)**
  - `discord-intents.png` — Disabling Public Bot & enabling Message Content Intent
  - `discord-settings.png` — W.A.S.A.T. Discord Companion Channel settings (`#notify` & `#chat`)
  - `discord-notify-reaction.png` — Single-line `#notify` alert with Emoji Reaction acknowledgment
- **Google OAuth (`google-oauth-setup.md`)**
  - `google-apis.png` — Enabling Google Calendar API & Google Tasks API in GCP
  - `google-redirect-uris.png` — Configuring the 3 Authorized Redirect URIs
  - `google-consent-production.png` — Publishing Status (Testing vs. In Production)
- **Host Presence & 20-20-20 Breaks (`presence-setup.md`)**
  - `presence-settings.png` — W.A.S.A.T. Presence & 20-20-20 Wellness Break panel
  - `presence-cubic-break.png` — Virtual HoloCubic `BREAK_COMPANION` countdown view

## How to Enable a Screenshot

Each setup guide already contains commented placeholders pointing to `../images/<filename>.png`, for example:

```markdown
<!-- Screenshot: ![Model Role Hub](../images/model-role-hub.png) -->
```

Drop the matching `.png` (or `.webp`) file into this directory and remove the `<!-- Screenshot: ... -->` HTML comment wrapper to display it cleanly on GitHub. Ensure all screenshots blur or redact real API keys, tokens, personal balances, and user IDs before committing.
