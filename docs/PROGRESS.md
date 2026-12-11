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
- [x] **Milestone 3 — Scheduler, Pomodoro & Cubic Gateway**
  - Files: `backend/app/scheduler/*`, `backend/app/cubic_gateway/*`.
  - Scheduler: APScheduler engine lifecycle, `max_delay_hours` expiration window protection, CRUD & day/week/month timeline aggregation.
  - Pomodoro: Timer state machine (`running`, `paused`, `completed`, `aborted`), tick loop, EventBus progress updates, and SQLite `pomodoro_sessions` persistence.
  - Cubic Gateway: Four-state machine (`IDLE`, `FINANCE_POPUP`, `POMODORO`, `AGENT_NOTIFY`), `/ws/cubic` WebSocket hub (virtual web + hardware), strict Unicode code-point (`len(str)`) truncation (`last_tx.title <= 16`, `category/name <= 8`, `top_categories <= 4`, `next_event <= 24`, `task_title <= 20`, `title <= 16`, `message <= 60`).
  - Architecture: Cubic Gateway subscribes to EventBus with zero imports from `agent/` or `llm/`.
  - Verified: `ruff check backend` (0 errors), `pytest backend/tests` (17 passed).
- [x] **Milestone 4 — Dual-Track LLM & Agent**
  - Files: `backend/app/llm/*`, `backend/app/agent/*`, `backend/app/finance/drafts.py`.
  - Dual-Track LLM: `OpenAICompatibleClient` (default) & `LiteLLMClient` (lazy import, graceful degradation when uninstalled) implementing `LLMClient` Protocol.
  - Multi-Currency & HITL: Dynamic accounts/currencies/categories options (`/finance/options`), isolated currency summary (never mixed), and two-phase Draft -> Confirm/Cancel HITL accounting.
  - Error Separation: Clear mapping between Firefly HTTP 422 (`FIREFLY_VALIDATION_ERROR`) and HTTP 503 (`FIREFLY_UNAVAILABLE`).
  - Timezone-Aware Prompt: Injects user's exact local ISO datetime, weekday, and UTC offset from IANA timezone (e.g. `Asia/Taipei`, `Europe/Dublin`).
  - Memory: L1 profile with `previous_value` history retention, plus FTS5 trigram full-text search with automatic 1-2 char CJK LIKE fallback.
  - Controlled Loop: `StepOutcome` agent loop with `max_steps=6` guard, streaming text, tool calls, and structured draft cards over SSE.
  - Verified: `ruff check backend` (0 errors), `pytest backend/tests` (23 passed), all files < 300 lines, `main.py` 72 lines (< 80).
- [ ] **Milestone 5 — Unified React Dashboard & Virtual Cubic** *(Next)*
  - Target: `frontend/` (Vite + React + TS + Tailwind + Recharts) + 68×46mm `VirtualCubicFrame` connected to `/ws/cubic`.

## Key Decisions & Reminders

- **Environment:** Conda `wasat` (Python 3.11, Node.js 20, pnpm 10).
- **Dev Sandbox:** Firefly III isolated on `http://localhost:18080` (`wasat-dev` PAT configured in root `.env`). Real Firefly container is strictly untouched.
- **Run Backend Locally:** `uvicorn app.main:app --app-dir backend --reload --port 8000` → Swagger UI at `http://localhost:8000/docs`.