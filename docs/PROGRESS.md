# W.A.S.A.T. Development Progress

> **Purpose:** Ultra-compact checkpoint for OpenClaw / contributors to resume context across sessions or Windows ↔ WSL switches with minimal token usage. Keep this file under 60 lines.

## Milestone Status

- [x] **Phase 1 MVP (Milestones 0 – 6.1, v0.1.1)**
  - Core DB (SQLite WAL + FTS5), Firefly III adapter, APScheduler + 1s Pomodoro, `/ws/cubic`, Dual-Track LLM (`openai` + lazy `litellm`), HITL accounting, React Dashboard & Virtual Cubic, Docker Compose.

## Phase 2A — Companion Channels, Proactive Companion, Habits & Sync

- [x] **Milestone 7 — GitHub-Style Habit Tracker & Heatmap (`habits/`)**
  - `habits` & `habit_logs` tables, IANA timezone daily check-ins, Streak & 365-day level 0–4 SVG heatmap (`HabitHeatmap.tsx`), `HabitLoggedEvent` Cubic notify, Agent `list_habits`/`log_habit` tools, `HabitsPage.tsx`.
- [x] **Milestone 8.1 — Firefly Categories/Tags, Cash Destination & L1 Hygiene (`finance/`, `agent/`)**
  - **Firefly & Tags:** `list_categories`/`list_tags`; `tags_json` in drafts; withdrawal Cash account default; L1 inline edit/delete.
- [x] **Milestone 9 & 9.1 — Discord Bot & Channel Enhancements (`channels/discord/`, `habits/`, `finance/`)**
  - Multi-draft collecting per turn; `conversation_id` isolation; asset account native currency inheritance; habit `end_date`; `/help` slash command.
- [x] **Milestone 10 & 10.1 — Reminder Personification & Google Calendar/Tasks Push (`proactive/`, `integrations/google/`)**
  - Reminder personification via Worker LLM; Google OAuth 2.0; Calendar v3 & Tasks v1 one-way push.
- [x] **Milestone 11A & 11.1 — Agent Sync, Weekly Habits, Diary Module, Monthly Reports & Sliding Window Fix**
  - `synced_providers` in scheduler; weekly ISO habits; `diary/` module; `reports/` monthly letter; dynamic sliding window `DESC LIMIT 40`.
- [x] **Milestone 12 — Loop Splitting, Muting, Schedule Tools & Google Two-Way Sync (`agent/`, `cubic_gateway/`, `integrations/google/`)**
  - **Loop & Muting:** Split `history.py` (loop.py 235L); persisted tool call/result turns into SQLite; filtered internal tool records in conversation detail; `UserRepliedEvent` + transient TTL auto-clear notify toast across channels (`wasat_dismissed_notify_ts`).
  - **Agent Schedule Tools:** `schedule_tools.py` with `list_schedules` (date/status filters), `update_schedule`, `complete_schedule`, `delete_schedule` with safety guards.
  - **Google Bidirectional Sync:** `pull_service.py` with `emit_event=False` anti-loop, `syncToken` + `410 Gone` reset for Calendar, `updatedMin` + habit protection for Tasks; APScheduler pull job (`5..60m`) & `POST /sync-now?direction=both|push|pull`; Google sync badges in Timeline.
  - **Verified:** `ruff check` (0 errors), `pytest` (75 passed), `tsc --noEmit` (0 errors), `pnpm build` (0 errors), all files <= 300 lines (`main.py` 67L).

## Key Decisions & Reminders

- **Environment:** Conda `wasat` (Python 3.11, Node.js 20+, pnpm 10).
- **Dev Sandbox:** Firefly III isolated on `http://localhost:18080`. Real Firefly container is strictly untouched.
- **Run Backend:** `uvicorn app.main:app --app-dir backend --reload --port 8000`
- **Run Frontend:** `pnpm --dir frontend dev` → `http://localhost:5173`
