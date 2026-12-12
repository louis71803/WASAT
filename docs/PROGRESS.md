# W.A.S.A.T. Development Progress

> **Purpose:** Ultra-compact checkpoint for OpenClaw / contributors to resume context across sessions or Windows ↔ WSL switches with minimal token usage. Keep this file under 60 lines.

## Milestone Status

- [x] **Phase 1 MVP (Milestones 0 – 6.1, v0.1.1)**
  - Core DB (SQLite WAL + FTS5), Firefly III adapter, APScheduler + 1s Pomodoro, `/ws/cubic`, Dual-Track LLM (`openai` + lazy `litellm`), HITL accounting, React Dashboard & Virtual Cubic, Docker Compose.

## Phase 2A — Companion Channels, Proactive Companion, Habits & Sync

- [x] **Milestone 7 — GitHub-Style Habit Tracker & Heatmap (`habits/`)**
  - `habits` & `habit_logs` tables, IANA timezone daily check-ins, Streak & 365-day level 0–4 SVG heatmap (`HabitHeatmap.tsx`), `HabitLoggedEvent` Cubic notify, Agent `list_habits`/`log_habit` tools, `HabitsPage.tsx`.
- [x] **Milestone 8 — Proactive Companion, Feature Toggles, Persona CRUD & Chat UX (`proactive/`)**
  - **M7 Fix:** Fixed-height single-line tooltip bar in `HabitHeatmap.tsx` + `<svg onMouseLeave>` (zero flicker).
  - **Proactive Engine:** `proactive_rules` (4 disabled defaults), `is_in_quiet_hours` overnight check, Worker LLM routing (`get_llm_client_for_provider`), `interval/daily/weekly/monthly/cron` APScheduler sync, `ProactiveMessageEvent` -> Cubic `AGENT_NOTIFY` + Web `ProactiveToast`.
  - **Feature Toggles & Persona CRUD:** `feature_{habits,proactive,reviews}_enabled` in `/api/v1/settings` + `FeatureModulesPanel`; `POST`/`DELETE /api/v1/agent/personas` (last-persona protection) + first-chat onboarding hint.
  - **Chat & DEV/PROD UX:** `ChatMessageBubble.tsx` (Markdown + DEV-only tool debug cards), 0ms Optimistic UI, DEV-only test-run trigger in `ProactiveCompanionPanel.tsx`.
  - Verified: `ruff check` (0 errors), `pytest` (42 passed), `tsc --noEmit` (0 errors), `pnpm build` (0 errors).

## Key Decisions & Reminders

- **Environment:** Conda `wasat` (Python 3.11, Node.js 20+, pnpm 10).
- **Dev Sandbox:** Firefly III isolated on `http://localhost:18080`. Real Firefly container is strictly untouched.
- **Run Backend:** `uvicorn app.main:app --app-dir backend --reload --port 8000`
- **Run Frontend:** `pnpm --dir frontend dev` → `http://localhost:5173`
