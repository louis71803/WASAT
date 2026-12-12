# W.A.S.A.T. Development Progress

> **Purpose:** Ultra-compact checkpoint for OpenClaw / contributors to resume context across sessions or Windows ↔ WSL switches with minimal token usage. Keep this file under 60 lines.

## Milestone Status

- [x] **Phase 1 MVP (Milestones 0 – 6.1, v0.1.1)**
  - **M0–M3:** Reference audit, FastAPI skeleton (`main.py` < 80 lines), SQLite WAL + FTS5 trigram, Fernet secrets, EventBus, Firefly III adapter, APScheduler, Pomodoro 1s tick, `/ws/cubic` 4-state hub + Unicode truncation.
  - **M4–M5.6:** Dual-track LLM (`openai` + lazy `litellm`), `/v1/models` discovery & LiteLLM YAML import, HITL two-phase accounting (`transaction_drafts` + whitelist validation), L1 profile + FTS5/LIKE memory, `save_user_preference`, `transfer` & recent tx delete, React Dashboard + `VirtualCubicFrame`.
  - **M6–M6.1:** Production Docker Compose (`expose: 8000`, nginx SPA/SSE/WS, optional `with-firefly` profile), `env`/`firefly_target` health badge, conversation archive/safe delete, 30-day windows, `PersonaEditorModal`, chat IME multiline input.

## Phase 2A — Companion Channels, Proactive Companion, Habits & Sync

- [x] **Milestone 7 — GitHub-Style Habit Tracker & Heatmap (`habits/`)**
  - DB & Events: Added `habits`, `habit_logs`, `idx_habit_logs_habit_date` (`core/database.py`), and `HabitLoggedEvent` (`core/events.py`).
  - Backend: `app/habits/{schemas,service,heatmap,router}.py` mounted at `/api/v1/habits`; user IANA timezone daily check-ins, streak calculation (`current_streak` / `longest_streak`), undo (`DELETE /logs/{log_id}`), and 365-day level 0–4 heatmap aggregation.
  - Cubic & Agent: `cubic_gateway/hub.py` pushes `AGENT_NOTIFY` (`level="info"`, `avatar_mood="happy"`, `ttl_sec=8`) on `HabitLoggedEvent`; `agent/habit_tools.py` adds `list_habits` and fuzzy-matching `log_habit`.
  - Frontend: `src/api/habits.ts`, pure SVG `HabitHeatmap.tsx` (52 weeks, month/weekday labels, 0–4 levels, custom accent colors, hover tooltip, legend), `HabitFormModal.tsx`, `HabitCard.tsx`, and `HabitsPage.tsx` in Navbar.
  - Verified: `ruff check backend` (0 errors), `pytest backend/tests` (36 passed), `pnpm exec tsc --noEmit` (0 errors), `pnpm build` (0 errors).

## Key Decisions & Reminders

- **Environment:** Conda `wasat` (Python 3.11, Node.js 20+, pnpm 10).
- **Dev Sandbox:** Firefly III isolated on `http://localhost:18080`. Real Firefly container is strictly untouched.
- **Run Backend:** `uvicorn app.main:app --app-dir backend --reload --port 8000`
- **Run Frontend:** `pnpm --dir frontend dev` → `http://localhost:5173`
