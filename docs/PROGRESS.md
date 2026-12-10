# W.A.S.A.T. Development Progress (Phase 1 MVP)

> **Purpose:** Ultra-compact checkpoint for OpenClaw / contributors to resume context across sessions or Windows ↔ WSL switches with minimal token usage. Keep this file under 60 lines.

## Milestone Status

- [x] **Milestone 0 — Reference Audit**
  - Output: `docs/REFERENCE_AUDIT.md` (Aggie loop/memory/scheduler distillation & HoloCubic 320×240 `/ws/cubic` verification).
  - Specs updated to `docs/ARCHITECTURE.md` (v1.2).
- [x] **Milestone 1 — Backend Skeleton & Health Check**
  - Files: `backend/app/core/{config.py, schemas.py}`, `backend/app/main.py` (52 lines), `backend/tests/test_health.py`.
  - Verified: `ruff check backend` (0 errors), `pytest backend/tests` (2 passed).
- [x] **Milestone 2 — Core DB, Settings & Finance**
  - Files: `backend/app/core/{database.py, security.py, events.py}`, `backend/app/settings/*`, `backend/app/finance/*`.
  - SQLite: WAL mode, foreign keys, all 8 tables + FTS5 trigram full-text search with triggers.
  - Security: Fernet symmetric encryption at rest with `sk-****1234` masking on API responses.
  - EventBus: Lightweight async EventBus (`TransactionRecordedEvent`, etc.).
  - Finance: Firefly III REST API v1 adapter, top-4 category aggregation ('其他' merge), and graceful 503 fallback.
  - Verified: `ruff check backend` (0 errors), `pytest backend/tests` (10 passed).
- [ ] **Milestone 3 — Scheduler, Pomodoro & Cubic Gateway** *(Next)*
  - Target: `scheduler/` (APScheduler + timeline day/week/month + Pomodoro), `cubic_gateway/` (4-state machine, Unicode truncation, `/ws/cubic` hub).
- [ ] **Milestone 4 — Dual-Track LLM & Agent**
  - Target: `llm/` (OpenAI SDK + lazy LiteLLM), `agent/` (persona MD, L1 profile + FTS5 memory, `max_steps=6` tool loop, SSE chat).
- [ ] **Milestone 5 — Unified React Dashboard & Virtual Cubic**
  - Target: `frontend/` (Vite + React + TS + Tailwind + Recharts) + 68×46mm `VirtualCubicFrame` connected to `/ws/cubic`.

## Key Decisions & Reminders

- **Environment:** Conda `wasat` (Python 3.11, Node.js 20, pnpm 10).
- **Dev Sandbox:** Firefly III isolated on `http://localhost:18080` (`wasat-dev` PAT configured in root `.env`). Real Firefly container is strictly untouched.
- **Run Backend Locally:** `uvicorn app.main:app --app-dir backend --reload --port 8000` → Swagger UI at `http://localhost:8000/docs`.