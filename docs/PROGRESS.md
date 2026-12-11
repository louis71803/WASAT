# W.A.S.A.T. Development Progress (Phase 1 MVP)

> **Purpose:** Ultra-compact checkpoint for OpenClaw / contributors to resume context across sessions or Windows ↔ WSL switches with minimal token usage. Keep this file under 60 lines.

## Milestone Status

- [x] **Milestone 0 — Reference Audit**
  - Output: `docs/REFERENCE_AUDIT.md` & `docs/ARCHITECTURE.md` (v1.4).
- [x] **Milestone 1 — Backend Skeleton & Health Check**
  - Files: `backend/app/core/{config.py, schemas.py}`, `backend/app/main.py` (< 80 lines).
- [x] **Milestone 2 — Core DB, Settings & Finance**
  - SQLite WAL + FTS5 trigram, Fernet encryption + `sk-****1234` masking, async `EventBus`, Firefly III adapter.
- [x] **Milestone 3 — Scheduler, Pomodoro & Cubic Gateway**
  - APScheduler (`max_delay_hours` guard), timeline aggregation, Pomodoro state machine, `/ws/cubic` 4-state hub + Unicode truncation.
- [x] **Milestone 4 — Dual-Track LLM & Agent**
  - Dual-track LLM (`OpenAICompatibleClient` + lazy `LiteLLMClient`), multi-currency isolation, two-phase HITL accounting (`transaction_drafts`), IANA timezone prompt injection, L1 profile + FTS5/LIKE memory, `max_steps=6` SSE loop.
- [x] **Milestone 5 — Unified React Dashboard & Virtual Cubic**
  - Stack: Vite + React + TypeScript (`strict: true`, zero `any`) + Tailwind CSS + Recharts + Zustand + lucide-react.
  - Pages & Simulator: `DashboardPage`, `AgentPage`, `TimelinePage`, `SettingsPage`, and 68×46mm `VirtualCubicFrame` (5 keys, 4 states over `/ws/cubic`).
- [x] **Milestone 5.5 — Bug Fixes & LLM Provider Upgrades (Production Ready)**
  - Fix 1 (Cubic/Pomodoro Realtime Sync): Clean 1s `asyncio.Task` Pomodoro tick emitting `PomodoroUpdatedEvent`; cubic hub 10s background task auto-refreshing IDLE clock & next schedule; top-level persistent `/ws/cubic` in `App.tsx` + local 1s clock sync.
  - Fix 2 (Named LLM Providers & Discovery): SQLite `llm_providers` table; keyless local endpoint bypass (`localhost`/`127.0.0.1`/`host.docker.internal`); inline probe `test-llm`; model discovery via `GET /v1/models`; LiteLLM `config.yaml` import (`yaml.safe_load`).
  - Fix 3 (Quick Expense Currency Sync): `QuickExpenseForm` auto-syncs currency from selected account; added explicit currency dropdown, eliminating Firefly HTTP 422 errors.
  - Verified: `ruff check backend` (0 errors), `pytest backend/tests` (27 passed), `pnpm exec tsc --noEmit` (0 errors), `pnpm build` (built in 3.29s), `main.py` 76 lines (< 80), all `.py/.ts/.tsx` <= 300 lines.

## Key Decisions & Reminders

- **Environment:** Conda `wasat` (Python 3.11, Node.js 20+, pnpm 10).
- **Dev Sandbox:** Firefly III isolated on `http://localhost:18080`. Real Firefly container is strictly untouched.
- **Run Backend:** `uvicorn app.main:app --app-dir backend --reload --port 8000`
- **Run Frontend:** `pnpm --dir frontend dev` → `http://localhost:5173`
