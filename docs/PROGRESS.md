# W.A.S.A.T. Development Progress

> **Purpose:** Ultra-compact checkpoint for OpenClaw / contributors to resume context across sessions or Windows ↔ WSL switches with minimal token usage. Keep this file under 60 lines.

## Milestone Status

- [x] **Phase 1 MVP (Milestones 0 – 6.1, v0.1.1)**
  - Core DB (SQLite WAL + FTS5), Firefly III adapter, APScheduler + 1s Pomodoro, `/ws/cubic`, Dual-Track LLM (`openai` + lazy `litellm`), HITL accounting, React Dashboard & Virtual Cubic, Docker Compose.

## Phase 2A — Companion Channels, Proactive Companion, Habits & Sync

- [x] **Milestones 7 – 10.1 — Habits, Proactive Companion, Discord Bot & Google Push**
  - `habits/` heatmap & `end_date`; Firefly categories/tags & L1 inline edit/delete; `channels/discord/` 6 slash commands & multi-draft isolation; reminder personification; Google OAuth 2.0 & Calendar/Tasks push.
- [x] **Milestones 11A – 12.1 — Weekly Habits, Diary, Monthly Reports, Google Two-Way Sync & Hotfixes (`v0.6.1`)**
  - Weekly ISO habits; `diary/` FTS5; `reports/` monthly letter; sliding window `DESC LIMIT 40`; `schedule_tools.py` CRUD; Google incremental pull w/ anti-loop; UTC wall-clock Pomodoro; `substr` date query & zeroed todo/all-day duration.
- [x] **Milestone 11B — Optional Semantic Vector Memory (`v0.7.0`)**
  - `memory_embeddings` table; pure `httpx` `embedding_client.py` (dual-mode `provider`/`custom`); `sqlite-vec` + `python-cosine` fallback; EventBus background indexing; RRF ($k=60$) hybrid search & toggleable Top-K auto-recall.

## Phase 2.5 — Companion Experience & Channel Decoupling

- [x] **Milestone 13A — Standalone Notification Center, Discord `#notify`/`#chat` Split, Multi-Bubbles & Shared Daily Thread**
  - **Decompression & Bug Fixes:** Split `channels/discord/message_handler.py` (`manager.py` <= 210L); fixed `[MM/DD HH:MM]` timestamp echo (`history.py` prefixes `user` only + `bubbles.py` defensive strip); fixed HoloCubic `IDLE` stale `next_event` via `cubic_gateway/idle_context.py` & startup `cleanup_past_pending_schedules`.
  - **Notifications (`notifications/`):** Standalone `notifications` table, lazy `expired` settlement, `done`/`dismissed` ack emitting `NotificationAckedEvent`, 30-day fulfillment stats, and `acknowledge_notification` Agent tool; decoupled `proactive/` & `reports/` from `messages`.
  - **Discord & Multi-Bubbles:** Strict `#notify` silence, draft confirm cards routed to `#notify` (with inline fallback); `chat_bubble_split_enabled` + `agent/bubbles.py` (`|||` code-fence safe) with Discord `typing()` pacing and Web stacked bubbles.
  - **Shared Daily Main Thread (`agent/daily_rotation.py`):** 04:00 logical day + 2h idle protection, startup/lazy archiving, Web/Discord unified `channel="main"` (`/conversations/daily`, `/rotate`, `/new`), and 48h archived previous-day continuity (`< 6` msgs).
  - **Frontend:** `api/notifications.ts`, `NotificationDrawer.tsx` + `Navbar.tsx` unread bell badge, `ProactiveToast.tsx` (`✓ 做了`/`✕ 沒做`), `FeatureModulesPanel.tsx` bubble toggle, `AgentPage.tsx` daily thread + `ChatMessageBubble.tsx` stacked bubbles.
  - **Verified:** `ruff check` (0 errors), `pytest` (91 passed), `tsc --noEmit` (0 errors), `pnpm build` (0 errors), `main.py` 67L, all source files <= 300L.
- [x] **Milestone 13A.1 — Hotfix (`v0.8.1`, BUG-010 & BUG-011)**
  - **BUG-010:** Added `_normalize_account_name` in `finance/drafts.py` to strip trailing currency suffixes (e.g. `(TWD)`) for `source_name`/`destination_name` and inherit currency cleanly; updated `agent/persona.py` Firefly account injection to `"Name" [currency: CODE]` with pure-name rule; made draft warnings channel-neutral in `agent/tools.py` & `channels/discord/views.py`.
  - **BUG-011:** Added temporal verification & anti-repetition guardrails to `agent/persona.py` `build_system_prompt`.
  - **Verified:** `ruff check` (0 errors), `pytest` (96 passed incl. `test_m13a_1_hotfix.py`), `main.py` 67L, all modified/new `.py` <= 300L.

## Key Decisions & Reminders

- **Environment:** Conda `wasat` (Python 3.11, Node.js 20+, pnpm 10).
- **Dev Sandbox:** Firefly III isolated on `http://localhost:18080`. Real Firefly container is strictly untouched.
- **Run Backend:** `uvicorn app.main:app --app-dir backend --reload --port 8000`
- **Run Frontend:** `pnpm --dir frontend dev` → `http://localhost:5173`
