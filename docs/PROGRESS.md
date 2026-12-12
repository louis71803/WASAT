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
- [x] **Milestone 9 — Discord Bot Companion Channel (`channels/discord/`)**
  - **Core & Docker:** `discord.py>=2.4.0` in `requirements.txt` (lazy-imported); `INSTALL_OPTIONAL=false` build ARG in `Dockerfile.backend` & `docker-compose.yml`.
  - **Backend Module:** Fernet-encrypted Bot Token, numeric allowlist guard, HITL `DraftConfirmView` with `validation_warnings` button lock, 5 zero-token slash commands (`/summary`, `/habit`, `/today`, `/pomo`, `/new`), EventBus `ProactiveMessageEvent` push, and dynamic start/stop lifecycle (`/api/v1/channels/discord/*`).
  - **Frontend UI:** `DiscordChannelPanel.tsx` in `SettingsPage.tsx` with Message Content Intent reminder and live status badge.
  - Verified: `ruff check` (0 errors), `pytest` (52 passed), `tsc --noEmit` (0 errors), `pnpm build` (0 errors), `docker compose config` (0 errors).

## Key Decisions & Reminders

- **Environment:** Conda `wasat` (Python 3.11, Node.js 20+, pnpm 10).
- **Dev Sandbox:** Firefly III isolated on `http://localhost:18080`. Real Firefly container is strictly untouched.
- **Run Backend:** `uvicorn app.main:app --app-dir backend --reload --port 8000`
- **Run Frontend:** `pnpm --dir frontend dev` → `http://localhost:5173`
