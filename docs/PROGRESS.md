# W.A.S.A.T. Development Progress

> **Purpose:** Ultra-compact checkpoint for OpenClaw / contributors to resume context across sessions or Windows ↔ WSL switches with minimal token usage. Keep this file under 60 lines.

## Milestone Status

- [x] **Phase 1 MVP (Milestones 0 – 6.1, v0.1.1)**
  - Core DB (SQLite WAL + FTS5), Firefly III adapter, APScheduler + 1s Pomodoro, `/ws/cubic`, Dual-Track LLM (`openai` + lazy `litellm`), HITL accounting, React Dashboard & Virtual Cubic, Docker Compose.

## Phase 2A — Companion Channels, Proactive Companion, Habits & Sync

- [x] **Milestone 7 — GitHub-Style Habit Tracker & Heatmap (`habits/`)**
  - `habits` & `habit_logs` tables, IANA timezone daily check-ins, Streak & 365-day level 0–4 SVG heatmap (`HabitHeatmap.tsx`), `HabitLoggedEvent` Cubic notify, Agent `list_habits`/`log_habit` tools, `HabitsPage.tsx`.
- [x] **Milestone 8.1 — Firefly Categories/Tags, Cash Destination & L1 Hygiene (`finance/`, `agent/`)**
  - **Firefly & Tags:** `list_categories` & `list_tags` pagination; `options.tags` in `/api/v1/finance/options`; `tags_json` in `transaction_drafts`; `propose_transaction` resets unknown category to `""` (no silent auto-select) and filters unknown tags.
  - **Cash Account Guard:** `withdrawal` with empty/Cash destination omits `destination_name` key in payload, letting Firefly apply system `(Cash account)`.
  - **L1 Hygiene:** `PATCH`/`DELETE /api/v1/agent/memory/profile/{id}` API, `delete_user_preference` Agent tool (exact key deletion), `ProfileFactCard.tsx` inline edit/delete UI, and `TagSelector.tsx` for draft/expense forms.
- [x] **Milestone 9 & 9.1 — Discord Bot & Channel Enhancements (`channels/discord/`, `habits/`, `finance/`)**
  - **Multi-Draft & Isolation:** Multi-draft collecting per turn; `GET /api/v1/finance/drafts?conversation_id=` scoped isolation prevents stale cross-thread draft cards.
  - **Currency Auto-Inheritance:** Unspecified/empty currency in `propose_transaction` automatically inherits matched Firefly asset account native `currency_code`.
  - **Habit End Date & Tool:** `end_date` (YYYY-MM-DD) in `habits` schema & UI; `create_habit` Agent tool with duplicate-name guard.
  - **Discord UX:** `/help` zero-token command with usage & conversation examples; warning lock on `DraftConfirmView` confirm button; multi-draft Embed cards per turn.

- [x] **Milestone 10 & 10.1 — Reminder Personification & Google Calendar/Tasks One-Way Push (`proactive/`, `integrations/google/`)**
  - **Reminder Personification:** `ReminderTriggeredEvent` converted into persona-guided chat message via Worker LLM, stored in latest active thread, and pushed via `ProactiveMessageEvent` (zero duplicate Cubic alerts, Discord DM/channel push, and friendly offline fallback).
  - **Google Integration:** Zero-bloat `httpx` async client for Google OAuth 2.0, Calendar API v3 (`schedule` -> Event), and Tasks API v1 (`todo`/`reminder` and habits with `end_date` -> Task).
  - **M10.1 Fixes:** Fixed `AgentPage.tsx` `+ New Chat` reset via `initializedRef`; hardened Google OAuth credentials handling.

- [x] **Milestone 11A — Agent Sync Fix, Weekly Habits, Diary Module & Monthly Reports**
  - **Agent Sync & Observability:** Ensured Agent `create_schedule`/`create_habit` tools invoke official services with EventBus emission for Google Sync; `synced_providers: list[str]` attached to schedule items via SQLite `LEFT JOIN external_sync_links`.
  - **Weekly Habits:** `frequency_type` (`daily` | `weekly`) & `target_per_week` (1–7 days); ISO week calculations with in-progress week persistence; UI progress bars and Discord `/today`, `/habit` adaptation.
  - **Diary Module (`diary/`):** SQLite `diary_entries` & `diary_fts` FTS5 trigram (1–2 char CJK fallback to LIKE); `feature_diary_enabled` toggle; Agent `write_diary`/`search_diary` tools; AgentPage left tab `[💬 對話] | [📓 日記]`.
  - **Monthly Reports (`reports/`):** Multi-currency isolation aggregator (Firefly, Focus, Habits, Diary); Worker LLM persona monthly letter; APScheduler 1st of month 09:00 + Docker late catch-up; TimelinePage subtab `[📅 時間線與番茄鐘] | [📊 月度總結報表]`.
  - **Verified:** `ruff check` (0 errors), `pytest` (67 passed), `tsc --noEmit` (0 errors), `pnpm build` (0 errors), all source files <= 300 lines, `main.py` 67 lines.

## Key Decisions & Reminders

- **Environment:** Conda `wasat` (Python 3.11, Node.js 20+, pnpm 10).
- **Dev Sandbox:** Firefly III isolated on `http://localhost:18080`. Real Firefly container is strictly untouched.
- **Run Backend:** `uvicorn app.main:app --app-dir backend --reload --port 8000`
- **Run Frontend:** `pnpm --dir frontend dev` → `http://localhost:5173`
