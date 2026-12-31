<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/guides/images/wasat-banner-dark.png" />
    <source media="(prefers-color-scheme: light)" srcset="docs/guides/images/wasat-banner-light.png" />
    <img src="docs/guides/images/wasat-banner-light.png" width="420" alt="W.A.S.A.T." />
  </picture>
</p>

[English](README.md) | [繁體中文](README.zh-TW.md)

# W.A.S.A.T.

**W**orkflow, **A**ccounting, **S**chedule & **A**mbient **T**erminal

![License: MIT](https://img.shields.io/badge/License-MIT-D97757?style=flat-square)
![Version: v0.22.1](https://img.shields.io/badge/Version-v0.22.1-4F8A6E?style=flat-square)
![Backend: FastAPI | Python 3.11](https://img.shields.io/badge/Backend-FastAPI%20%7C%20Python%203.11-3776AB?style=flat-square)
![Frontend: React 18 | TypeScript](https://img.shields.io/badge/Frontend-React%2018%20%7C%20TypeScript-3178C6?style=flat-square)
![2.5D Avatar: zeikar/iki (WebGL2)](https://img.shields.io/badge/2.5D%20Avatar-zeikar%2Fiki%20(WebGL2)-B45309?style=flat-square)

An open-source, self-hosted, warm-hearted personal life companion platform unifying a 2.5D interactive desktop avatar ([zeikar/iki](https://github.com/zeikar/iki)), multi-persona layered memory, zero-intrusion double-entry accounting ([Firefly III](https://github.com/firefly-iii/firefly-iii)), timezone-aware scheduling & habits, safe web search & adaptive stickers, 20-20-20 eye-care breaks, and a browser-simulated ambient terminal — **zero physical hardware required to start**.

<!-- 📸 TODO Screenshot (Hero): ![W.A.S.A.T. Dashboard & 2.5D Companion](docs/guides/images/readme-hero-dashboard.png) -->

---

## Core Highlights (`v0.22.1`)

### 1. Warm Companion UI, Official Brand, Pixel Mascot & 2.5D Interactive Avatars
- **Warm Study & Espresso Themes + Official Brand Identity:** Dual warm light/dark palette, pure MIT `<canvas>` ambient watercolor dot-wave backdrop, borderless collapsible sidebar with real History API URL routing (`/` · `/timeline` · `/timeline/reports` · `/habits` · `/agent` · `/agent/diary` · `/settings`), L8 origami brand icon + M2 mirrored wordmark, single-screen Bento finance overview (daily line / cumulative budget / category bar views with click-to-edit modals), and minimalist chat + handwritten diary workspaces.
- **Single-Instance WebGL2 2.5D Companion (`zeikar/iki`):** Smooth floating circular avatar gliding between the sidebar and chat/diary stages with an ultra-thin outer Pomodoro progress ring, mouse eye tracking, and interactive poke reactions.
- **Multi-Rail Pixel Mascot:** Lightweight `16×16` crisp SVG pixel companion patrolling across sidebar, 2.5D avatar, and onboarding/demo cards with parabolic rail hops, hover micro-reactions, idle sleep, and expense/habit celebration sync (toggleable in Settings).
- **Official Open-Source Twins (Castor & Pollux):** 26/28 expressive facial states distributed via the standalone `assets-twins-v1` release downloader (`scripts/download-official-avatars.bat` / `tools/download_official_avatars.py`), cleanly isolated from your private `custom/` avatars.

<!-- 📸 TODO Screenshot: ![Official Twins Castor & Pollux Showcase](docs/guides/images/twins-showcase.png) -->
<!-- 📸 TODO Screenshot: ![W.A.S.A.T. Chat Workspace & 2.5D Interactive Avatar](docs/guides/images/readme-chat-25d-avatar.png) -->

### 2. Multi-Persona Layering & Humanized Companion
- **Zero-Sharding Single-SQLite Memory Split:** **Layer A (Shared)** stores objective life records (accounting, schedules, L1 topic-grouped profile, L3 weekly-rhythm briefs, people, diaries, Open-Loops); **Layer B (Persona-Isolated)** keeps independent daily main threads, relationship policies, reaction signals, `.iki` appearance bindings, dual-track L4 dreaming, and clean handoffs without persona bleed.
- **Natural Conversation Cadence:** Compact tool receipt pills, code-safe staggered bubble reveals, dual-end quoted replies (Discord-style hover toolbar on Web + native Reply on Discord), Discord burst debounce merging, `react_only` emoji-only acknowledgments, and 3-tier dynamic sampling (`0.45 / 0.75 / 0.95`) with parameter-level 400 caching.
- **Living Presence:** Opportunistic Open-Loop care (combines calendar, idle pauses, and Pomodoro gaps instead of rigid alarms), Gate 4 expression afterglow & poke memories, and a 0-Token lightweight Lorebook.

### 3. Safe Web Radar & Adaptive Stickers / Memes
- **3-Tier Zero-Barrier Web Search + 3-Layer Reverse Firewall:** Supports Lv.0 keyless free RSS news, Lv.1 Tavily / Brave web & community search, and Lv.2 custom RSS / self-hosted SearXNG. Protected by hidden-HTML sanitization + random Nonce sandboxes, a **same-turn 18 write-tool hard lock** (never lets web text touch Firefly or Google Calendar), and SSRF / URL exfiltration allowlists.
- **Privacy-Safe Interest Radar:** Organically accumulates generalized interests from conversation, applies an editorial gate (`>= 8/10`) for single-item idle sharing, and enforces a 30-day cooldown on dismissed topics.
- **Adaptive Stickers & Memes:** Automatically catalogs chat-shared `meme_sticker` images (zero censorship, original quality), isolates `official / custom / collected` tracks, supports optional GIPHY / Klipy with 3-tier user-controlled content ratings, adapts frequency via EMA, and recognizes Discord native stickers & built-in GIFs visually.

<!-- 📸 TODO Screenshot: ![W.A.S.A.T. Discord Bot Companion, Stickers & Emoji Ack](docs/guides/images/readme-discord-bot.png) -->

### 4. Accounting, Time, Safety Backups, Onboarding & Unified 5-Role AI Hub
- **Zero-Intrusion Firefly III Accounting:** Multi-currency isolation (`TWD`, `USD`, `EUR`, etc.), HITL two-step confirmation cards, post-entry editing of tags/fields, and one-click delete.
- **Schedule, Habits, Presence & 5-State HoloCubic:** Cross-timezone scheduling & Pomodoro, click-to-edit timeline & todos, zero-cost smart schedule categorization (with top-event chart tooltips), bidirectional incremental **Google Calendar & Tasks** sync (linked with notification acks), daily & ISO weekly habit heatmaps, zero-dependency host presence (`tools/presence_agent.py`) + **20-20-20 micro-break engine**, and a built-in **68×46 mm Virtual HoloCubic Simulator** sharing `/ws/cubic` (`IDLE`, `FINANCE_POPUP`, `POMODORO`, `AGENT_NOTIFY`, `BREAK_COMPANION`).
- **WAL Hot Backup & Restore:** Safe online SQLite WAL backups (`sqlite3.backup()`) with optional secret scrubbing, SHA-256 zip export, automatic daily 04:15 7-snapshot retention, and guarded restore (Zip-Slip check, integrity verification, pre-restore snapshot, and Fernet key check).
- **Spotlight Onboarding & 4-Act Zero-Write Interactive Demo:** Contextual per-page tour with rounded SVG `<mask>` cutout, frosted-glass cards, dual-mode scroll lock, and a zero-write cross-page interactive sandbox demo (chat & tool receipts → habit check-in & heatmap → Pomodoro green ring → staged clean teardown & seamless Settings handoff) with parabolic mascot hops. Replay anytime from **Settings** (see [`docs/ONBOARDING_AND_DEMO_GUIDE.md`](docs/ONBOARDING_AND_DEMO_GUIDE.md)).
- **Unified Provider Pool & 5-Role AI Hub:** Configure one provider pool (OpenAI / Gemini-compatible / keyless local Ollama / LiteLLM Proxy) to route `Chat` / `Worker` / `Embedding` / `Vision` / `Decision`. Supports up to **10 mixed image/PDF files** per turn with browser-side `pdf-lib` splitting, partner attachment replies, and dual-protocol **System One (`/v1/systemone`)** / **OpenAI Chat JSON** 10-domain routing (Gates 1–4, strict Fail-Open).

<!-- 📸 TODO Screenshot: ![W.A.S.A.T. Settings & Unified Five-Role AI Hub](docs/guides/images/readme-settings-model-hub.png) -->

---

## Quick Start

### Option 1: Windows One-Click Launch (Recommended for Windows)

Requires **Docker Desktop** running (plus Python 3.11+ if you want the silent background host presence agent):

```powershell
git clone https://github.com/louis71803/WASAT.git
cd WASAT
copy infra\.env.example .env

# Optional: download the official 2.5D twins (Castor & Pollux, assets-twins-v1)
scripts\download-official-avatars.bat

# Double-click or run to start Docker + background presence agent + open browser
start-wasat.bat
```

Use **`stop-wasat.bat`** anytime to cleanly stop both the background presence agent and Docker containers.

### Option 2: Universal Docker Compose (macOS / Linux / Windows)

```bash
git clone https://github.com/louis71803/WASAT.git
cd WASAT
cp infra/.env.example .env

# Optional: download official 2.5D twins (Castor & Pollux)
python tools/download_official_avatars.py

# Default (connects to your existing Firefly III / local LLM):
docker compose -f infra/docker-compose.yml up -d

# Or All-in-One fresh install (includes bundled Firefly III + MariaDB):
# Set FIREFLY_BASE_URL=http://firefly-core:8080 in .env first, then run:
docker compose -f infra/docker-compose.yml --profile with-firefly up -d
```

Open **`http://localhost:3000`** in your browser to finish setup inside **Settings** (set `INSTALL_OPTIONAL=true` in `.env` and rebuild with `--build` if you want optional `litellm` and C-accelerated `sqlite-vec`).

### Option 3: Local Contributor Development

See [`docs/DEV_SETUP_GUIDE.md`](docs/DEV_SETUP_GUIDE.md) for the Conda `wasat` environment, isolated Firefly III dev sandbox (`port 18080`), hot-reload commands, and offline test suite (`ruff`, `pytest`, `tsc`, `pnpm build`).

---

## Setup Guides Hub

Detailed walkthroughs live in `docs/guides/en/` (and are also readable directly inside the app via the **`📖`** buttons in **Settings**):

| Category | Guide | Summary |
| :--- | :--- | :--- |
| **AI Models & Decision** | [AI Models & Decision Gate Guide](docs/guides/en/ai-models-setup.md) | Unified provider pool, 5 streamlined role rows, multimodal 10-file/PDF uploads & Gates 1–4 (`System One` / `Chat JSON`). |
| **5 AI Role Manuals** | [Chat](docs/guides/en/role-chat.md) · [Worker](docs/guides/en/role-worker.md) · [Embedding](docs/guides/en/role-embedding.md) · [Vision](docs/guides/en/role-vision.md) · [Decision](docs/guides/en/role-decision.md) | Plain-language explanations for each of the 5 AI model roles and recommended choices. |
| **Web Radar & Stickers** | [Safe Web Radar & Stickers Guide](docs/guides/en/web-radar-and-stickers.md) | Lv.0–2 web search, 3-layer reverse firewall, dynamic interest seeds, custom stickers & optional GIPHY/Klipy EMA pacing. |
| **Firefly III** | [Firefly III Integration Guide](docs/guides/en/firefly-setup.md) | Existing ledger vs. `--profile with-firefly` vs. `18080` dev sandbox, PAT creation, multi-currency & HITL safety. |
| **Discord Bot** | [Discord Bot Integration Guide](docs/guides/en/discord-setup.md) | Developer Portal intents, allowlist, `#notify` Emoji ack, `#chat` stickers/GIFs/Reply quotes, debounce & 6 zero-token slash commands. |
| **Google Sync** | [Google OAuth Setup Guide](docs/guides/en/google-oauth-setup.md) | Calendar & Tasks APIs, 3 Redirect URIs, Production mode (no 7-day expiry) & anti-loop bidirectional sync. |
| **Host Presence** | [Host Presence & 20-20-20 Guide](docs/guides/en/presence-setup.md) | Privacy guarantee, `start-wasat.bat` / `setup-presence-autostart.bat`, 20-20-20 rhythm & `BREAK_COMPANION`. |
| **Architecture & Guides** | [Architecture Spec](docs/ARCHITECTURE.md) · [Onboarding & Demo Guide](docs/ONBOARDING_AND_DEMO_GUIDE.md) · [Screenshots & Icons Map](docs/guides/images/README.md) | System architecture, SQLite schemas, Spotlight Tour & 4-act demo handbook, `/ws/cubic` protocol, and visual asset checklist. |

---

## Roadmap

- [x] **`v0.1.0` – `v0.22.1` (242 Automated Backend Tests Passing):** Core life infrastructure (Firefly III, Scheduler, Pomodoro, Habits, Google 2-Way Sync, Diary, Monthly Reports, Discord Bot), Warm Study UI & Official Brand Identity (L8 icon / M2 wordmark), Bento Dashboard, `zeikar/iki` 2.5D Official Twins, Multi-Rail Pixel Mascot, Multi-Persona Layered Memory & L4 Dual-Track Dreaming, Humanization Phases 1–5 (Open-Loops, Safe Web Radar & 3-Layer Firewall, Dynamic Interests, Adaptive Stickers/Memes), Minimalist Settings Overhaul, History API URL Routing, Click-to-Edit Timeline, Smart Schedule Categories, WAL Hot Backup/Restore (daily 7-snapshot retention), and Spotlight Onboarding with a 4-Act Zero-Write Interactive Sandbox Demo.
- [ ] **Open-Source Polish & UI Refinements (`M15G`):** Full de-personalization sweep for sample/test fixtures, remaining page micro-interactions, and optional manual twin banter.
- [ ] **Phase 2B (Physical Hardware):** Native 68×46 mm HoloCubic Lua + LVGL app (`holocubic/`) sharing the 5-state `/ws/cubic` protocol.
- [ ] **`v1.0.0` Official Open-Source Release (`M16`):** Complete `react-i18next` multi-language UI extraction (`en` / `zh-TW`) and formal `v1.0.0` release.

---

## Acknowledgements & Inspirations

W.A.S.A.T. is built independently on FastAPI + single-file SQLite WAL, inspired by and integrating with outstanding open-source projects:

- **[Firefly III](https://github.com/firefly-iii/firefly-iii)** — Mature open-source double-entry accounting engine integrated without intrusion via its official REST API v1.
- **[G4W (MoFrom-FG/G4W)](https://github.com/MoFrom-FG/G4W)** — Grateful to the author for inspiring personal life-agent loops, proactive companion reflection, L4 long-term memory consolidation ("dreaming"), and timeline concepts; W.A.S.A.T. independently re-architected these ideas on FastAPI + SQLite WAL.
- **[Stretchly](https://github.com/hovancik/stretchly)** — Wonderful open-source break reminder app (BSD-2-Clause) that inspired W.A.S.A.T.'s 20-20-20 eye-care micro-breaks, hourly stretch rhythm, and health-first ergonomics.
- **[HoloCubic Apps](https://github.com/clocteck/holocubic-apps)** — Reference for 68×46 mm desktop ambient terminal display specs and the Lua + LVGL ecosystem behind our shared 5-state `/ws/cubic` protocol.
- **[zeikar/iki (`@ikijs/engine`)](https://github.com/zeikar/iki)** — Grateful for the lightweight, high-efficiency WebGL2 2.5D character rendering and motion parameter engine powering our real-time browser companion with minimal overhead.

---

## License

- **Source Code:** Released under the **MIT License** — see [LICENSE](LICENSE).
- **Official 2.5D Twin Assets (Castor & Pollux `.iki` models):** Licensed under **CC BY-NC-SA 4.0** — see [LICENSE-ASSETS.md](frontend/public/assets/avatar/official/LICENSE-ASSETS.md).
