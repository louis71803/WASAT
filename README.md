[English](README.md) | [繁體中文](README.zh-TW.md)

# W.A.S.A.T.

**W**orkflow, **A**ccounting, **S**chedule & **A**mbient **T**erminal

An open-source, self-hosted, modular personal life companion platform unifying zero-intrusion double-entry accounting ([Firefly III](https://github.com/firefly-iii/firefly-iii)), timezone-aware scheduling & habits, a human-like 5-layer memory agent, 20-20-20 sedentary wellness breaks, and an event-driven desktop ambient display — complete with a built-in browser simulator so no physical hardware is required to get started.

> **Current Release (`v0.10.1`):** Phase 1 (MVP), Phase 2A (Habits, Proactive Companion, Discord, Google Two-Way Sync, Diary, Monthly Reports & Hybrid Semantic Memory), and Phase 2.5 (Channel Decoupling, 5-Layer Memory & Nightly Dreaming, Two-Stage Safe Forget, Host Presence & 20-20-20 Break Companion) are complete.

---

## Core Highlights

- **Zero-Intrusion Firefly III Accounting**
  - Strictly isolated multi-currency analytics (`TWD`, `USD`, `EUR`, etc.) with automatic native account currency inheritance and currency-suffix normalization.
  - **HITL Two-Step Confirmation:** Chatting about expenses, income, or transfers generates editable draft cards (with categories & tags) before touching your ledger, plus one-click delete for erroneous recent entries.
- **Dual-Track LLM Providers & Optional Semantic Memory**
  - Manage named LLM profiles across OpenAI-compatible endpoints, local **Ollama**, or **LiteLLM Proxy** (keyless local endpoints supported), plus optional native `litellm` and a lightweight **background Worker model** for reminders, monthly letters, diary notes, and nightly dreaming.
  - Optional **L2 Hybrid Semantic Memory** combining SQLite FTS5 with OpenAI-compatible `/embeddings` (`sqlite-vec` accelerated or zero-dependency Python cosine fallback) using RRF ranking and toggleable Top-K auto-recall.
- **Human-Like 5-Layer Memory & Evolution Engine**
  - **Shared Daily Main Thread:** Web and Discord share one unified daily thread (`04:00` logical rollover + 2-hour idle safeguard + seamless previous-day context continuity), with code-safe multi-bubble pacing.
  - **Standalone Notification Center & Context Guard:** Decouples proactive check-ins, reminders, and breaks from chat history with 30-day fulfillment stats and zero-token away/desk context silencing.
  - **Auto Daily Diary, Margin Feedback & Nightly L4 Dreaming:** Generates silent daily digests and standalone persona margin notes without altering user text, learns from Discord Emoji Reactions, and consolidates facts/people/relationship policies overnight.
  - **Two-Stage Safe Forget:** Read-only scan → explicit user confirmation → locked deletion + irreversible SHA-256 hash tombstones to prevent forgotten memories from ever resurfacing.
- **Schedule, Pomodoro, Flexible Habits, Monthly Reports & Google Sync**
  - Cross-timezone APScheduler timeline (`day` / `week` / `month`), UTC wall-clock Pomodoro, daily & ISO weekly habit heatmaps, automated persona-written monthly review reports, and pure-`httpx` **Google Calendar & Tasks** bidirectional incremental sync (`syncToken` / `updatedMin` with anti-loop protection).
- **Host Presence, 20-20-20 Micro-Breaks & 5-State Virtual HoloCubic**
  - Zero-dependency host presence script (`tools/presence_agent.py`, privacy-first: idle seconds & fullscreen flag only) with browser fallback and a health-first 20-20-20 eye-care & hourly stretch break engine.
  - Built-in **68×46 mm Virtual HoloCubic Simulator** sharing 100% of the `/ws/cubic` 5-state protocol (`IDLE`, `FINANCE_POPUP`, `POMODORO`, `AGENT_NOTIFY`, `BREAK_COMPANION`) ready for future physical hardware.

---

## Architecture Overview

```text
[Web SPA / Notif / Virtual Cubic]  [tools/presence_agent.py]  [Discord Bot]  [Google APIs]  [(P2B) HoloCubic]
        │ REST / SSE / WS              │ Local Heartbeat 15s   │ #chat/#notify   ▲ ▼ REST       │ LAN WS
========▼==============================▼=======================▼=================│=│============▼============
                            W.A.S.A.T. Modular Monolith (FastAPI + SQLite WAL)
   ┌──────────────────┐   ┌────────────────────┐   ┌───────────────────┐   ┌─────────────────────────────┐
   │  agent/ & llm/   │   │ scheduler/ habits/ │   │     finance/      │   │        presence/            │
   │  5-Layer Memory  │──►│ diary/ notif/      │   │ Firefly Adapter   │   │ Host Heartbeat + 20-20-20   │
   │  Safe Forget     │   │ Pomodoro + FTS5    │   │ (REST v1 + HITL)  │   │ Break Engine                │
   └────────┬─────────┘   └─────────┬──────────┘   └─────────┬─────────┘   └──────────────┬──────────────┘
            │                       └────────────┬───────────┴────────────────────────────┘
            ▼                                    ▼
   [Single SQLite WAL + FTS5]         [core/events.py (Async EventBus)]
                                        ├──► cubic_gateway/ (5-State /ws/cubic Hub)
                                        ├──► proactive/ · reports/ · memory_consolidation/ (L4 Dreaming)
                                        ├──► channels/discord/ (#notify, #chat, 6 Slash Commands, Reactions)
                                        └──► integrations/google/ (EventBus Push + Incremental Pull)
```

For full table schemas, strict module dependency rules, REST contracts, and `/ws/cubic` payload caps, see [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

---

## Quick Start

### Option 1: Production Docker (Recommended)

Requires **Git**, **Docker**, and **Docker Compose**.

```bash
git clone https://github.com/louis71803/WASAT.git
cd WASAT
cp infra/.env.example .env
```

- **Connect to Existing Firefly III / Local LLM (Default):**
  Set `FIREFLY_BASE_URL=http://host.docker.internal:<your-firefly-port>` (and optional local LLM URL like `http://host.docker.internal:11434/v1`) in `.env`, then run:
  ```bash
  docker compose -f infra/docker-compose.yml up -d
  ```
- **All-in-One Fresh Stack (Bundled Firefly III + MariaDB):**
  Set `FIREFLY_BASE_URL=http://firefly-core:8080` in `.env`, then run:
  ```bash
  docker compose -f infra/docker-compose.yml --profile with-firefly up -d
  ```
- **Optional Heavy Packages (`litellm` / `sqlite-vec`):**
  The default image stays lightweight (with `discord.py` and pure-Python cosine vector search built in). To include native `litellm` and `sqlite-vec`, set `INSTALL_OPTIONAL=true` in `.env` and run:
  ```bash
  docker compose -f infra/docker-compose.yml up -d --build
  ```

Open **`http://localhost:3000`** in your browser to complete initial configuration in **Settings**. Persistent data is stored in `./data/wasat.db`.

### Option 2: Local Development Mode (Contributors)

Requires **Conda** (or Python 3.11+ & Node.js 20+ / `pnpm`) and **Docker Desktop** for the isolated Firefly III sandbox (`port 18080`, never touches a real ledger).

```bash
# 1. Create Conda environment & copy env template
conda env create -f environment.yml
conda activate wasat
cp infra/.env.example .env

# 2. Start isolated Firefly III dev sandbox (http://localhost:18080)
docker compose -f infra/docker-compose.dev.yml up -d

# 3. Terminal 1 — FastAPI backend (http://localhost:8000, docs at /docs)
uvicorn app.main:app --app-dir backend --reload --port 8000

# 4. Terminal 2 — Vite + React frontend (http://localhost:5173)
cd frontend && pnpm install && pnpm dev
```

Run verification checks (all tests are 100% mocked and offline):

```bash
ruff check backend
pytest backend/tests
cd frontend && pnpm exec tsc --noEmit && pnpm build
```

---

## Setup Guides Hub

Detailed integration walkthroughs live in `docs/guides/en/` to keep this README concise:

| Topic | Guide | Summary |
| :--- | :--- | :--- |
| **Firefly III** | [Firefly III Setup Guide](docs/guides/en/firefly-setup.md) | Existing instance vs. `--profile with-firefly` vs. port `18080` dev sandbox, PAT creation, multi-currency & HITL safety. |
| **Discord Bot** | [Discord Bot Setup Guide](docs/guides/en/discord-setup.md) | Developer Portal intents (`Message Content Intent`), allowlist, `#notify`/`#chat` split, reactions & 6 zero-token slash commands. |
| **Google Sync** | [Google OAuth Setup Guide](docs/guides/en/google-oauth-setup.md) | Calendar & Tasks APIs, 3 Redirect URIs, bidirectional incremental sync (`syncToken`/`updatedMin`), and Production mode (no 7-day expiry). |
| **Host Presence** | [Host Presence & 20-20-20 Break Guide](docs/guides/en/presence-setup.md) | Privacy guarantee, `tools/presence_agent.py` (Windows Tier-1 + macOS/Linux fallback), 20-20-20 rhythm & `BREAK_COMPANION`. |
| **Architecture** | [Architecture Specification (`v2.7`)](docs/ARCHITECTURE.md) | Complete module dependency matrix, SQLite schemas, REST APIs, and `/ws/cubic` 5-state contract. |

---

## Roadmap

- [x] **Phase 1 MVP (`v0.1.0` – `v0.1.1`):** Modular FastAPI + SQLite WAL/FTS5 core, Firefly III multi-currency & HITL accounting, dual-track LLM Agent, timezone-aware scheduler/Pomodoro, React SPA, 4-state Virtual HoloCubic, and Production Docker Compose.
- [x] **Phase 2A (`v0.2.0` – `v0.7.0`):** Daily & ISO weekly habit heatmaps, proactive companion, Discord Bot (6 slash commands & HITL buttons), Google Calendar & Tasks bidirectional incremental sync, built-in diary, monthly summary reports, and optional L2 Hybrid semantic vector memory (`sqlite-vec` / Python cosine).
- [x] **Phase 2.5 (`v0.8.0` – `v0.10.1`):** Standalone Notification Center & compliance stats, Discord `#notify`/`#chat` split, multi-bubble pacing, shared daily main thread, 5-layer memory & nightly L4 dreaming, diary margin feedback, two-stage safe forget & SHA-256 tombstones, zero-dependency host presence agent (dual-slot host/browser priority & live countdown), 20-20-20 break engine, and 5th HoloCubic state (`BREAK_COMPANION`).
- [ ] **Multimodal & Optional Decision Gate:** Image & PDF ingestion across Web/Discord (receipts/invoices, schedules/posters, document Q&A) and an optional lightweight Decision gate.
- [ ] **Frontend i18n (`v1.0.0`):** Full multi-language localization (`react-i18next`) once core companion screens stabilize.
- [ ] **Phase 2B (Physical Hardware):** Native HoloCubic Lua + LVGL app (`holocubic/`) sharing `/ws/cubic` and one-click LAN deployment.
- [ ] **Phase 3 (Voice & Ambient Companion):** Push-to-Talk voice input (`i2s` → STT), pixel companion sprite packs, and ambient desk visuals.

---

## Acknowledgements & Inspirations

W.A.S.A.T. is an independent open-source project built from scratch on FastAPI + single-file SQLite WAL, inspired by and integrating with outstanding community projects:

- **[Firefly III](https://github.com/firefly-iii/firefly-iii)** — Mature open-source double-entry accounting engine integrated strictly without intrusion via its official REST API v1.
- **[G4W (MoFrom-FG/G4W)](https://github.com/MoFrom-FG/G4W)** — Grateful to the author for inspiring personal life-agent loops, proactive companion reflection, L4 long-term memory consolidation ("dreaming"), and timeline concepts; W.A.S.A.T. re-architected these ideas independently on FastAPI + single SQLite WAL.
- **[Stretchly](https://github.com/hovancik/stretchly)** — Wonderful open-source break reminder app (BSD-2-Clause) that inspired W.A.S.A.T.'s 20-20-20 eye-care micro-breaks, hourly stretch rhythm, and health-first reminder ergonomics.
- **[HoloCubic Apps](https://github.com/clocteck/holocubic-apps)** — Reference for 68×46 mm desktop ambient terminal display constraints and the Lua + LVGL ecosystem that shaped our hardware/simulator-shared `/ws/cubic` protocol.

---

## License

Released under the **MIT License** — see [LICENSE](LICENSE) for details.
