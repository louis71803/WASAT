# W.A.S.A.T.

**W**orkflow, **A**ccounting, **S**chedule & **A**mbient **T**erminal

An open-source, self-hosted, modular personal life agent platform that unifies double-entry accounting ([Firefly III](https://www.firefly-iii.org/)), timezone-aware scheduling & Pomodoro tracking, long-term memory, and an event-driven ambient desktop display ([HoloCubic](https://clocteck.com/pages/holocubic)) — with a built-in browser simulator so no hardware is required to get started.

> **Project Status:** Phase 1 MVP (Core Backend + Unified Web Dashboard + Virtual Cubic Simulator) is feature-complete for local development. Production Docker packaging (`v0.1.0` release) is coming next.

---

## Key Features (Phase 1 MVP)

- **Zero-Intrusion Firefly III Accounting**
  - Connects to your existing or freshly deployed Firefly III instance via official REST API v1.
  - **Multi-Currency Isolation:** Tracks spending and budgets strictly per currency (e.g., `TWD`, `EUR`, `USD`) without mixing totals.
  - **Human-in-the-Loop (HITL) Two-Step Confirmation:** When logging expenses via chat, the AI Agent creates an editable transaction draft card first — you verify or adjust the amount, currency, asset account, and category before anything touches your ledger.
- **Dual-Track LLM Agent & Local Memory**
  - **Track A (Default / Beginner-Friendly):** Official OpenAI SDK supporting any OpenAI-compatible endpoint (OpenAI, DeepSeek, Gemini-compatible, Ollama, proxies).
  - **Track B (Optional / Power Users):** Lazy-loaded `LiteLLM` support for native Claude, multi-provider routing, and fallbacks.
  - **Structured Local Memory:** Single SQLite database (`WAL` mode) with action-verified user profile facts (with change history) and zero-dependency FTS5 keyword search (plus CJK short-query fallback).
  - **Customizable Personas:** Markdown-based persona editor with dynamic timezone & current-time injection.
- **Timezone-Aware Scheduler, Timeline & Pomodoro**
  - Built on `APScheduler` + SQLite (`WAL`) with `max_delay_hours` stale-reminder protection and full IANA timezone support (e.g., `Asia/Taipei`, `Europe/Dublin`).
  - Unified Day / Week / Month timeline views with category statistics and integrated Pomodoro focus sessions.
- **Unified Web Dashboard & Virtual HoloCubic Simulator**
  - Clean Vite + React + TypeScript + Tailwind SPA (`Dashboard`, `Agent`, `Timeline`, `Settings`).
  - Built-in **68×46 mm Virtual HoloCubic Simulator** connected over the exact same `/ws/cubic` WebSocket protocol planned for physical hardware, supporting 4 display states (`IDLE`, `FINANCE_POPUP`, `POMODORO`, `AGENT_NOTIFY`) and 5 simulated physical keys.

---

## Architecture Overview

```text
[Unified Web Dashboard + Virtual Cubic]      [(Phase 2A) Discord Bot]      [(Phase 2B) HoloCubic HW]
                  │ HTTP / SSE / WS                     │ Bot API                     │ LAN WebSocket
==================▼=====================================▼=============================▼===============
                           W.A.S.A.T. Core Backend (Python + FastAPI)
   ┌─────────────────┐   ┌───────────────────┐   ┌─────────────────┐   ┌───────────────────────────┐
   │  Agent & LLM    │   │ Scheduler/Pomodoro│   │ Finance Adapter │   │ Cubic Gateway (/ws/cubic) │
   │  (Dual-Track)   │   │ (APScheduler)     │   │ (HITL Drafts)   │   │ (4-State Event Subscriber)│
   └────────┬────────┘   └─────────┬─────────┘   └────────┬────────┘   └─────────────▲─────────────┘
            │                      └──────────┬───────────┘                          │
            ▼                                 ▼                                      │
     [SQLite WAL + FTS5]              [Async EventBus] ──────────────────────────────┘
                                              │
                                              ▼ REST API v1 (PAT)
                                     [Firefly III Instance]
```

See [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) and [`docs/PROJECT_BLUEPRINT.md`](docs/PROJECT_BLUEPRINT.md) for detailed schemas, module dependency rules, and the `/ws/cubic` JSON protocol.

---

## Quick Start (Development Mode)

### Prerequisites

- **Conda** (recommended) or Python 3.11+ & Node.js 20+ (`pnpm`)
- **Docker Desktop** (for running an isolated Firefly III sandbox or connecting to your own Firefly III)

### 1. Set Up Environment

```bash
# Create and activate the cross-platform Conda environment
conda env create -f environment.yml
conda activate wasat
```

### 2. Configure `.env` & Firefly III Sandbox

```bash
# Copy environment template to project root
cp infra/.env.example .env

# Start the isolated development Firefly III sandbox on http://localhost:18080
docker compose -f infra/docker-compose.dev.yml up -d
```

Open `http://localhost:18080`, create a Personal Access Token (**Options → Profile → OAuth**), and paste it into `.env` as `FIREFLY_API_TOKEN` (along with your LLM API key if using the Agent).

> **Already running Firefly III?** Skip the dev sandbox and set `FIREFLY_BASE_URL` and `FIREFLY_API_TOKEN` in `.env` to point directly to your existing instance.

### 3. Run Backend & Frontend

Open two terminals (both inside the `wasat` Conda environment):

```bash
# Terminal 1 — FastAPI Backend (http://localhost:8000, API docs at /docs)
uvicorn app.main:app --app-dir backend --reload --port 8000
```

```bash
# Terminal 2 — React Web Dashboard (http://localhost:5173)
cd frontend
pnpm install
pnpm dev
```

Open **`http://localhost:5173`** in your browser to access the dashboard and Virtual HoloCubic simulator.

### 4. Run Tests & Checks

```bash
# Backend lint & unit tests (all mocked, never touches real Firefly data)
ruff check backend
pytest backend/tests

# Frontend strict type-check & production build
cd frontend && pnpm exec tsc --noEmit && pnpm build
```

---

## Roadmap

- [x] **Phase 1 (MVP):** Modular FastAPI backend, SQLite WAL + FTS5, Firefly III multi-currency & HITL accounting, dual-track LLM Agent, timezone-aware scheduler/Pomodoro, React Dashboard & Virtual Cubic Simulator.
- [ ] **v0.1.0 Packaging:** Production `Dockerfile`s + Nginx + `docker-compose.yml` (`--profile with-firefly`) for one-command self-hosting without manual terminals.
- [ ] **Phase 2A (Integrations & Intelligence):** Discord Bot channel, optional Google Calendar & Tasks sync, monthly financial/time review reports, optional `sqlite-vec` semantic memory plugin, and `react-i18next` localization.
- [ ] **Phase 2B (Physical Hardware):** Native HoloCubic Lua + LVGL app (`holocubic/package/`) & one-click LAN deployment over `/api/system/fs/upload`.
- [ ] **Phase 3 (Ambient Companion):** Push-to-Talk voice input (`i2s` → STT), Pixel Girl sprite packs & `service_ui` overlay bubbles, and ambient audio FFT music visualizer.

---

## License

TBD (MIT License planned — Firefly III is integrated strictly as an independent external service via its REST API).