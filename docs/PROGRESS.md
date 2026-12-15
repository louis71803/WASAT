# W.A.S.A.T. Development Progress

> **Purpose:** Ultra-compact checkpoint for OpenClaw / contributors to resume context across sessions or Windows ↔ WSL switches with minimal token usage. Keep this file under 60 lines.

## Milestone Status

- [x] **Phase 1 MVP (Milestones 0 – 6.1, v0.1.1)**
  - Core DB (SQLite WAL + FTS5), Firefly III adapter, APScheduler + 1s Pomodoro, `/ws/cubic`, Dual-Track LLM (`openai` + lazy `litellm`), HITL accounting, React Dashboard & Virtual Cubic, Docker Compose.

## Phase 2A — Companion Channels, Proactive Companion, Habits & Sync

- [x] **Milestone 7 — GitHub-Style Habit Tracker & Heatmap (`habits/`)**
  - `habits` & `habit_logs` tables, IANA timezone daily check-ins, Streak & 365-day level 0–4 SVG heatmap (`HabitHeatmap.tsx`), `HabitLoggedEvent` Cubic notify, Agent `list_habits`/`log_habit` tools, `HabitsPage.tsx`.
- [x] **Milestone 8.1 — Firefly Categories/Tags, Cash Destination & L1 Hygiene (`finance/`, `agent/`)**
  - `list_categories`/`list_tags`; `tags_json` in drafts; withdrawal Cash account default; L1 inline edit/delete.
- [x] **Milestone 9 & 9.1 — Discord Bot & Channel Enhancements (`channels/discord/`, `habits/`, `finance/`)**
  - Multi-draft collecting per turn; `conversation_id` isolation; asset account native currency inheritance; habit `end_date`; `/help` slash command.
- [x] **Milestone 10 & 10.1 — Reminder Personification & Google Calendar/Tasks Push (`proactive/`, `integrations/google/`)**
  - Reminder personification via Worker LLM; Google OAuth 2.0; Calendar v3 & Tasks v1 one-way push.
- [x] **Milestone 11A & 11.1 — Agent Sync, Weekly Habits, Diary Module, Monthly Reports & Sliding Window Fix**
  - `synced_providers` in scheduler; weekly ISO habits; `diary/` module; `reports/` monthly letter; dynamic sliding window `DESC LIMIT 40`.
- [x] **Milestone 12 — Loop Splitting, Muting, Schedule Tools & Google Two-Way Sync (`v0.6.0`)**
  - Split `history.py`; persisted tool turns in SQLite; `UserRepliedEvent` cross-channel toast clear; `schedule_tools.py` CRUD; Google Calendar/Tasks incremental pull (`pull_service.py`) with anti-loop.
- [x] **Milestone 12.1 — Hotfix BUG-006 ~ BUG-009 (`v0.6.1`)**
  - **Decompression:** Extracted `scheduler/timeline.py` (`service.py` 184L, `timeline.py` 175L) and `google/pull_helpers.py` (`pull_service.py` 244L).
  - **BUG-006:** `list_schedule_items` uses `substr(COALESCE(start_at, remind_at), 1, 10)` bounds; updated `list_schedules` prompt to leave `kind` empty for day queries.
  - **BUG-007:** Zeroed duration (`duration_min=0`, `is_all_day`) for todos, reminders, missing `end_at`, and all-day events; sanitized fake `00:00-23:59` `end_at`; clean Timeline UI labels + Agent completion-time guidance.
  - **BUG-008:** UTC wall-clock Pomodoro (`started_at`, `paused_at`, `accumulated_paused_sec`) with idempotent completion; live Pomodoro line in System Prompt + `get_pomodoro_status` tool; LLM-only `[MM/DD HH:MM]` local timestamp prefix in `history.py`.
  - **BUG-009:** Filtered `TimelineTodoList` & `DashboardPage` strictly to `todo`/`reminder`; Google Calendar pull marks past events `done`.
  - **Verified:** `ruff check` (0 errors), `pytest` (80 passed), `tsc --noEmit` (0 errors), `pnpm build` (0 errors), all files <= 300 lines (`main.py` 67L).

## Key Decisions & Reminders

- **Environment:** Conda `wasat` (Python 3.11, Node.js 20+, pnpm 10).
- **Dev Sandbox:** Firefly III isolated on `http://localhost:18080`. Real Firefly container is strictly untouched.
- **Run Backend:** `uvicorn app.main:app --app-dir backend --reload --port 8000`
- **Run Frontend:** `pnpm --dir frontend dev` → `http://localhost:5173`
