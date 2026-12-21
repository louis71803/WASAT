[English](README.md) | [繁體中文](README.zh-TW.md)

# W.A.S.A.T. `v0.13.1`

**W**orkflow, **A**ccounting, **S**chedule & **A**mbient **T**erminal

An open-source, self-hosted, modular personal life companion platform unifying zero-intrusion double-entry accounting ([Firefly III](https://github.com/firefly-iii/firefly-iii)), multimodal image & PDF reading, a unified five-role AI model hub with optional low-latency decision gates, human-like five-layer memory, timezone-aware scheduling & habits, 20-20-20 wellness breaks, and an event-driven desktop ambient display — complete with a built-in browser simulator so no physical hardware is required to get started.

> **Current Release (`v0.13.1`):** Phase 1 (MVP), Phase 2A, Phase 2.5, and Phase 2.6 (Unified 5-Role AI Hub, Multimodal Image/PDF Reading, and Dual-Protocol Optional Decision Gates) are 100% complete with **144/144 automated tests passing**.

---

## Core Highlights

- **Zero-Intrusion Double-Entry Accounting (Firefly III)**
  - Strict multi-currency isolation (`TWD`, `USD`, `EUR`, etc.), automatic native account currency inheritance, currency-suffix normalization, transfers, **HITL two-step confirmation cards**, one-click delete for mistakes, and post-entry editing of tags and fields on already-recorded transactions.
- **Unified Five-Role AI Model Hub & Optional Decision Gate**
  - Configure one shared provider connection pool (OpenAI-compatible, Gemini-compatible, local keyless Ollama, or LiteLLM Proxy) and route `Chat` / `Worker` / `Embedding` / `Vision` / `Decision` independently with per-role live probes.
  - Optional three-gate low-latency router: **9-domain tool pruning** (saving **>93%** tool tokens on casual chat) + conditional L2 recall + real-time mood reading (Gate 1), objective safe-forget consent lock (Gate 2), and zero-blocking semantic desk-schedule cache (Gate 3). Auto-adapts between native **System One (`/v1/systemone`)** and **OpenAI Chat JSON** with strict **Fail-Open** protection.
- **Multimodal Image & Batched PDF Reading (Web + Discord)**
  - Upload photos or PDFs via picker, drag-and-drop, `Ctrl+V` paste, or direct Discord `#chat` attachments; browser-side **`pdf-lib`** automatically splits large PDFs into safe 10-page batches.
  - Uses **Option C Golden Hybrid** vision bridging (`Vision` extracts structured text & 6 standard file categories → `Chat` executes persona replies & tools), with **30-day automatic unpinned raw file cleanup** (permanently retaining searchable text), **`📌` permanent pin protection**, and monthly review reminders.
- **Human-Like Five-Layer Memory, Nightly Dreaming & Safe Forget**
  - Web & Discord share one daily main thread (`04:00` rollover + 2-hour idle safeguard + cross-day continuity), code-safe multi-bubble pacing, **`#notify` single-line Emoji reaction ack**, and a standalone Notification Center (30-day fulfillment stats).
  - Manual diary with standalone persona margin feedback (optional auto-digest), Discord Reaction implicit signals, **L4 nightly dreaming** with one-click safe deduplication cleanup, optional **L2 Hybrid semantic memory** (`sqlite-vec` / pure-Python cosine), and a **two-stage safe forget pipeline** backed by irreversible SHA-256 hash tombstones.
- **Time Management, Habits & Wellness Companion**
  - Cross-timezone APScheduler timeline & UTC wall-clock Pomodoro, **Google Calendar & Tasks** bidirectional incremental sync (`syncToken` / `updatedMin`), daily & ISO weekly habit heatmaps, automated monthly review reports, privacy-first host presence detection + **20-20-20 micro-break engine**, and a **68×46 mm Virtual HoloCubic Simulator** sharing 100% of the `/ws/cubic` 5-state protocol (`IDLE`, `FINANCE_POPUP`, `POMODORO`, `AGENT_NOTIFY`, `BREAK_COMPANION`).

---

## Architecture Overview

```text
[Web SPA / pdf-lib / Virtual Cubic]  [tools/presence_agent.py]  [Discord Img/PDF]  [Google APIs]  [(P2B) HoloCubic]
        │ REST / SSE / WS                │ Local Heartbeat 15s   │ #chat / #notify    ▲ ▼ REST       │ LAN WS
========▼================================▼=======================▼====================│=│============▼============
                             W.A.S.A.T. Modular Monolith (FastAPI + SQLite WAL)
   ┌───────────────────┐   ┌────────────────────┐   ┌───────────────────┐   ┌─────────────────────────────┐
   │      agent/       │   │ scheduler/ habits/ │   │     finance/      │   │        presence/            │
   │ VisionBridge      │──►│ diary/ notif/      │   │ Firefly Adapter   │   │ Dual-Slot Host Heartbeat +  │
   │ ToolSelector (9d) │   │ Pomodoro + FTS5    │   │ (REST v1 + HITL)  │   │ 20-20-20 Engine + O(1) Cache│
   └────┬─────────┬────┘   └─────────┬──────────┘   └─────────┬─────────┘   └──────────────┬──────────────┘
        │         ▼                  │                        │                            │
        │  ┌──────────────┐          └────────────────────────┴────────────────────────────┘
        │  │  decision/   │                                   ▼
        │  │  Gate 1 / 2  │                 [core/ (Async EventBus + ScheduleVerdictCache)]
        │  │  & Gate 3    │                   ├──► cubic_gateway/ (5-State /ws/cubic Hub)
        ▼  └──────┬───────┘                   ├──► proactive/ · reports/ · memory_consolidation/ (L4 Dreaming)
   ┌──────────────▼───────┐                   ├──► channels/discord/ (#notify Emoji Ack, #chat Img/PDF, 6 Cmds)
   │  llm/ (5-Role Hub)   │                   └──► integrations/google/ (EventBus Push + Incremental Pull)
   │  Chat/Worker/Embed/  │
   │  Vision/Decision     │───► [Single SQLite WAL + FTS5 + data/attachments/YYYY-MM/]
   └──────────────────────┘
```

For complete SQLite schemas, strict module dependency rules, REST contracts, and `/ws/cubic` payload caps, see [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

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
  Set `FIREFLY_BASE_URL=http://host.docker.internal:<your-firefly-port>` (and optional local LLM URL like `http://host.docker.internal:11434/v1` or `http://host.docker.internal:4000/v1`) in `.env`, then run:
  ```bash
  docker compose -f infra/docker-compose.yml up -d
  ```
- **All-in-One Fresh Stack (Bundled Firefly III + MariaDB):**
  Set `FIREFLY_BASE_URL=http://firefly-core:8080` in `.env`, then run:
  ```bash
  docker compose -f infra/docker-compose.yml --profile with-firefly up -d
  ```
- **Optional Heavy Packages (`litellm` / `sqlite-vec`):**
  The default image stays lightweight (`discord.py`, `Pillow`, `pypdf`, and pure-Python cosine search are built in). To add native `litellm` and `sqlite-vec`, set `INSTALL_OPTIONAL=true` in `.env` and rebuild:
  ```bash
  docker compose -f infra/docker-compose.yml up -d --build
  ```

Open **`http://localhost:3000`** in your browser to finish setup in **Settings**. Persistent state lives in `./data/wasat.db` and `./data/attachments/`.

### Option 2: Local Development Mode (Contributors)

Requires **Conda** (or Python 3.11+ & Node.js 20+ / `pnpm`) and **Docker Desktop** for the isolated Firefly III sandbox (`port 18080`, never touches a real ledger).

```bash
# 1. Create Conda environment & copy env template
conda env create -f environment.yml
conda activate wasat
cp infra/.env.example .env

# 2. Start isolated Firefly III dev sandbox (http://localhost:18080)
docker compose -f infra/docker-compose.dev.yml up -d

# 3. Terminal 1 — FastAPI backend (http://localhost:8000, API docs at /docs)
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

Detailed configuration walkthroughs are organized in `docs/guides/en/` to keep this homepage clean:

| Topic | Guide | Summary |
| :--- | :--- | :--- |
| **AI Models & Decision** | [AI Models & Decision Gate Guide](docs/guides/en/ai-models-setup.md) | Single provider pool, 5-role routing hub (`Chat`/`Worker`/`Embedding`/`Vision`/`Decision`), L2 hybrid memory, multimodal PDF/images & dual-protocol Decision gates. |
| **Firefly III** | [Firefly III Setup Guide](docs/guides/en/firefly-setup.md) | Existing instance vs. `--profile with-firefly` vs. port `18080` dev sandbox, PAT creation, multi-currency, HITL drafts & post-entry edits. |
| **Discord Bot** | [Discord Bot Setup Guide](docs/guides/en/discord-setup.md) | Developer Portal intents (`Message Content Intent`), allowlist, `#notify` single-line Emoji ack, `#chat` image/PDF uploads & 6 zero-token slash commands. |
| **Google Sync** | [Google OAuth Setup Guide](docs/guides/en/google-oauth-setup.md) | Calendar & Tasks APIs, 3 Redirect URIs, Production mode (no 7-day expiry), bidirectional incremental sync & full Agent CRUD. |
| **Host Presence** | [Host Presence & 20-20-20 Break Guide](docs/guides/en/presence-setup.md) | Privacy statement, `tools/presence_agent.py` (Windows Tier-1 + macOS/Linux fallback), 20-20-20 rhythm, desk-only reminders & `BREAK_COMPANION`. |
| **Architecture** | [Architecture Specification (`v2.10`)](docs/ARCHITECTURE.md) | Complete module dependency matrix, SQLite schemas, REST APIs, and `/ws/cubic` 5-state contract. |

---

## Roadmap

- [x] **Phase 1 MVP (`v0.1.0` – `v0.1.1`):** FastAPI + SQLite WAL/FTS5 core, Firefly III multi-currency & HITL accounting, dual-track LLM Agent, timezone-aware scheduler/Pomodoro, React SPA, Virtual HoloCubic, and Production Docker Compose.
- [x] **Phase 2A (`v0.2.0` – `v0.7.0`):** Daily & ISO weekly habit heatmaps, proactive companion, Discord Bot (6 slash commands & HITL buttons), Google Calendar & Tasks bidirectional incremental sync, diary, monthly reports, and optional L2 Hybrid semantic vector memory.
- [x] **Phase 2.5 (`v0.8.0` – `v0.11.1`):** Standalone Notification Center, Discord `#notify`/`#chat` split with single-line Emoji ack, multi-bubble pacing, shared daily thread, 5-layer memory & L4 nightly dreaming + safe dedup cleanup, two-stage safe forget & SHA-256 tombstones, host presence agent, 20-20-20 break engine, 5th HoloCubic state (`BREAK_COMPANION`), post-entry transaction edits, and unified 5-role AI model routing hub.
- [x] **Phase 2.6 (`v0.12.0` – `v0.13.1`, 144/144 tests passing):** Multimodal image & batched PDF reading (Web + Discord, Option C vision bridge, 6 categories, 30-day cleanup + `📌` pin protection) and optional dual-protocol Decision gates (`auto` / native **System One** `/v1/systemone` / **OpenAI Chat JSON**, Gate 1/2/3 & Fail-Open).
- [ ] **M15 — Frontend UI/UX Redesign:** Comprehensive visual design system refresh, layout refinement, attachment library view, and polished dark/light ergonomics.
- [ ] **M16 — Frontend i18n (`react-i18next`) & `v1.0.0` Release:** Extract full bilingual UI locales (`en` / `zh-TW`) once M15 layouts stabilize and cut `v1.0.0`.
- [ ] **Phase 2B (Physical Hardware):** Native HoloCubic Lua + LVGL app (`holocubic/`) sharing `/ws/cubic` and one-click LAN deployment.
- [ ] **Phase 3 (Voice & Pixel Companion):** Push-to-Talk voice input (`i2s` → STT), pixel companion sprite packs, and ambient desk visuals.

---

## Acknowledgements & Inspirations

W.A.S.A.T. is an independent open-source project built from scratch on FastAPI + single-file SQLite WAL, inspired by and integrating with outstanding community projects:

- **[Firefly III](https://github.com/firefly-iii/firefly-iii)** — Mature open-source double-entry accounting core, integrated strictly without intrusion via its official REST API v1.
- **[G4W (MoFrom-FG/G4W)](https://github.com/MoFrom-FG/G4W)** — Grateful to the author for inspiring personal life-agent loops, proactive companion reflection, L4 long-term memory consolidation ("dreaming"), and timeline concepts; W.A.S.A.T. re-architected these ideas independently on FastAPI + single SQLite WAL.
- **[Stretchly](https://github.com/hovancik/stretchly)** — Wonderful open-source break reminder app (BSD-2-Clause) that inspired W.A.S.A.T.'s 20-20-20 eye-care micro-breaks, hourly stretch rhythm, and health-first reminder ergonomics.
- **[HoloCubic Apps](https://github.com/clocteck/holocubic-apps)** — Reference for 68×46 mm desktop ambient terminal display specifications and the Lua + LVGL ecosystem that laid the foundation for our hardware/simulator-shared 5-state `/ws/cubic` protocol.

---

## License

Released under the **MIT License** — see [LICENSE](LICENSE) for details.
