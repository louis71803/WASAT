# W.A.S.A.T. Development Progress (Phase 1 MVP)

> **Purpose:** Ultra-compact checkpoint for OpenClaw / contributors to resume context across sessions or Windows ↔ WSL switches with minimal token usage. Keep this file under 60 lines.

## Milestone Status

- [x] **Milestone 0 — Reference Audit**
  - Output: `docs/REFERENCE_AUDIT.md` & `docs/ARCHITECTURE.md` (v1.5).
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
- [x] **Milestone 5.5 — Bug Fixes & LLM Provider Upgrades**
  - Real-time Cubic 1s Pomodoro sync, persistent `/ws/cubic`, keyless local LLM endpoints, `/v1/models` discovery & LiteLLM YAML import.
- [x] **Milestone 5.6 — Agent HITL Guardrails, L1 Preference, Tier 1 Expansion & Architecture Decoupling**
  - Architecture: `main.py` decoupled to 41 lines (< 80) via `core/lifespan.py` & `api_router.py`. All `.py/.ts/.tsx` files <= 300 lines.
  - Agent Guardrails: Language-adaptive system prompt, live Firefly accounts/currencies snapshot injection, max 2-turn confirmation rule without plain-text card drawing.
  - HITL Whitelist Validation: `propose_transaction` enforces `abs(amount)` & accounts/currencies validation warnings (`validation_warnings`); frontend `DraftConfirmCard` highlights invalid fields in red, shows warning option, and locks commit button until valid.
  - L1 Preference Tool: `save_user_preference` tool persists verified lasting rules to `user_profile_facts` with `previous_value` history.
  - Tier 1 Expansion: `transfer` transactions, recent list (`/transactions/recent`), one-click delete (`DELETE /transactions/{id}`), and Firefly deep links in Dashboard.
  - Verified: `ruff check backend` (0 errors), `pytest backend/tests` (29 passed), `pnpm exec tsc --noEmit` (0 errors), `pnpm build` (built in 3.79s).
- [x] **Milestone 6 — Production Docker Packaging (v0.1.0 Release)**
  - Dockerfiles: `infra/Dockerfile.backend` (python:3.11-slim, uvicorn, /app/data mount) & `infra/Dockerfile.frontend` (multi-stage pnpm build + nginx:alpine, port 80).
  - Reverse Proxy: `infra/nginx.conf` (try_files SPA, SSE streaming unbuffered/no-cache proxy for /api/, persistent WebSocket upgrade for /ws/).
  - Compose & License: `infra/docker-compose.yml` (backend + frontend on port 3000, extra_hosts gateway, optional `with-firefly` profile on port 8080) & `LICENSE` (MIT).
  - Verified: `docker compose config` (valid syntax & profiles), `docker compose build` (0 errors, backend & frontend successfully built).
- [x] **Milestone 6.1 — Bugfix & UX Optimization (v0.1.1 Release)**
  - [BUG-001] Backend in `docker-compose.yml` uses `expose: ["8000"]` (avoids port 8000 collision with dev mode); `GET /api/v1/health` adds `env` & `firefly_target` with frontend Navbar badge.
  - [BUG-002] Conversation archive (`is_archived`) & safe delete (sets `source_message_id=NULL` on `user_profile_facts`, preserving L1 memory 100%).
  - [BUG-003] `list_recent_transactions` filters opening balance & >30d events; `list_schedule_items` defaults to 30-day upcoming horizon.
  - [BUG-004] `PersonaEditorModal.tsx` provides wide popup editor with variable chips (`{{USER_NAME}}`/`{{BOT_NAME}}`).
  - [BUG-005] Chat textarea auto-resizes; supports Enter newline + Ctrl/Cmd + Enter send with IME protection.
  - Verified: `ruff check` (0 errors), `pytest` (32 passed), `tsc --noEmit` (0 errors), `pnpm build` (built in 7.54s).

## Key Decisions & Reminders

- **Environment:** Conda `wasat` (Python 3.11, Node.js 20+, pnpm 10).
- **Dev Sandbox:** Firefly III isolated on `http://localhost:18080`. Real Firefly container is strictly untouched.
- **Run Backend:** `uvicorn app.main:app --app-dir backend --reload --port 8000`
- **Run Frontend:** `pnpm --dir frontend dev` → `http://localhost:5173`
