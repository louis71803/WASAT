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
  - **BUG-010 / BUG-011:** Account currency-suffix normalization in `finance/drafts.py`, `"Name" [currency: CODE]` prompt injection, channel-neutral draft warnings, and temporal/anti-echo guardrails.
- [x] **Milestone 13B-1 — Option B Context Guard, 5-Layer Memory Schema, Diary Margin Feedback, Discord Reactions & L4 Dreaming**
  - **Decompression:** Extracted `agent/context_blocks.py` (Firefly, real-time status & read-only Layer 3/4/5 loaders), reducing `agent/persona.py` to `<= 200L` with zero `agent -> memory_consolidation` imports.
  - **Option B + L1 Guard (`proactive/context_guard.py`):** Zero-token Pomodoro + non-all-day schedule silencing (`desk_only`, `proactive_desk_whitelist_keywords`, L1 `away_schedule_keywords > desk_work_keywords > whitelist`).
  - **5-Layer Memory & Signals (`core/schema_ddl_memory.py`):** Migrated `user_profile_facts` (provenance/status/expiry) & `diary_entries` (`agent_feedback`), added `memory_briefs`, `people_entities`, `relationship_policies`, `interaction_signals`; wired Discord `on_raw_reaction_add` & `_BOT_MESSAGE_CACHE`.
  - **Diary Feedback & L4 Dreaming (`diary/feedback.py`, `memory_consolidation/`):** Standalone margin feedback preserving original diary text; silent `auto_digest` daily logs; `asyncio.Lock` + 4h cooldown + fast (`ConversationTurnCompletedEvent`) / slow (`03:30` cron + startup catch-up) consolidation protecting `user_explicit` rows; `/api/v1/memory/consolidation/{status,run,overview}`.
  - **Frontend:** Desk whitelist & `desk_only` controls (`ProactiveCompanionPanel.tsx`), `✨ 自動日誌` badge + standalone `💬 夥伴頁邊批註` (`DiaryWorkspace.tsx`), and `api/consolidation.ts`.
  - **Verified:** `ruff check` (0), `pytest` (101 passed), `tsc --noEmit` (0), `pnpm build` (0), `main.py` 67L, `persona.py <= 200L`, all source files `<= 300L`.
- [x] **Milestone 13B-2 — `tools.py` Decompression, Two-Stage Safe Forget & Hash Tombstones, Entity CRUD, Export & Memory Dreaming Center**
  - **Decompression & Shared Lock:** Extracted `agent/finance_tools.py` (`tools.py` 174L) and `core/locks.py` (`CONSOLIDATION_LOCK`) with zero `agent -> memory_consolidation` imports.
  - **Safe Forget & Tombstones:** Added `forgotten_tombstones` & `forget_plans` (10-min TTL) DDL; `agent/tombstones.py` SHA-256 blocker integrated into `memory_consolidation/store.py`; `agent/forget_service.py` + `forget_tools.py` two-stage read-only scan → locked ID deletion → tombstone write → cleanup verification.
  - **CRUD & Export (`memory_consolidation/`):** Added `/people` & `/policies` CRUD (forced `user_explicit`), `/export` Markdown backup (zero forgotten plaintext), and `/forget/{plan,execute}` + `/tombstones` endpoints.
  - **Frontend:** `api/forgetMemory.ts` + expanded `api/consolidation.ts`, `MemoryDreamingPanel.tsx`, `MemoryEntitiesSection.tsx`, `MemoryPeopleList.tsx`, `ForgetMemoryModal.tsx` wired into `AgentMemoryPanel.tsx` (`🌙 做夢` tab).
  - **Verified:** `ruff check` (0), `pytest` (106 passed), `tsc --noEmit` (0), `pnpm build` (0), `main.py` 67L, `tools.py` 174L, all source files `<= 300L`.
- [x] **Milestone 13C — UX Fixes (`BUG-012`–`015`), Host Presence Agent, 20-20-20 Break Engine & HoloCubic `BREAK_COMPANION` (`v0.9.5`)**
  - **UX Fixes:** `BUG-012` (`AgentPage` null-conv clear, `draft_helpers.py` archived/>24h filter & auto-cancel superseded); `BUG-013` (`bubbles.py` fence/list/table-safe `\n\n` fallback, `history.py` keeps `|||` on last 3 assistant turns); `BUG-014` (`NotificationDrawer` portal + Esc); `BUG-015` (`MemoryEditModal` portal textarea).
  - **Presence & 20-20-20 Engine:** Zero-dep `tools/presence_agent.py` (Win32 Tier-1 + macOS/Linux best-effort); `backend/app/presence/` (`config`, `ideas`, `away_guard`, `break_ops`, `engine`, `router`) w/ in-memory heartbeats, idle reset, health-first pause switches & `/api/v1/presence/*`.
  - **HoloCubic 5th State & UI:** `BREAK_COMPANION` in `cubic_gateway/` (`HOME`/`RIGHT`/`LEFT` → `done`/`snooze`/`skip` via EventBus) + `BreakCompanionView.tsx`; `BreakPresencePanel.tsx` (dismissible privacy banner + preview triggers) + `App.tsx` browser fallback heartbeat; `.gitignore`/`.dockerignore` secret/source guard tests.
  - **Verified:** `ruff check` (0), `pytest` (113 passed), `tsc --noEmit` (0), Vite build (0), `main.py` 67L, `drafts.py` 212L, all `presence/` `<= 240L`, all source files `<= 300L`.
- [x] **Milestone 13C.1 — Hotfix (`v0.10.1`, BUG-016 & BUG-017)**
  - **BUG-016/017:** Dual-slot `_host_heartbeat`/`_browser_heartbeat` (60s priority, `host_connected`, `apply_config()`), Win32 32-bit `compute_win32_idle_sec()`, `127.0.0.1:3000` default, `pythonw`-safe `_log()`; live wall-clock delta + 5s/1s ticker in `BreakPresencePanel.tsx` (`pytest` 116 passed).
- [x] **Milestone 13C.2 — Hotfix (`v0.10.2`, BUG-018, BUG-019 & BUG-020)**
  - **BUG-018 / BUG-019:** Presence-aware `proactive/context_guard.py` (`user_away_from_desk`/`user_idle_from_desk`); `proactive/break_bridge.py` Worker persona bridge & `daily_rotation.py` main-thread sync across breaks/proactive/reminders/reports; `channels/discord/notify_dispatch.py` single-line `#notify` (`_NOTIFY_MESSAGE_CACHE` Emoji `done`/`dismissed` ack ending active `BREAK_COMPANION` via `NotificationAckedEvent`) + `#chat` bubbles.
  - **BUG-020:** Firefly `get_transaction`/`update_transaction` (`PUT` preserving splits), `PATCH /api/v1/finance/transactions/{tx_id}`, and Agent `list_recent_transactions` + `update_transaction`.
  - **Verified:** `ruff check` (0), `pytest` (120 passed), `main.py` 67L, all source files `<= 300L`.

## Key Decisions & Reminders

- **Environment:** Conda `wasat` (Python 3.11, Node.js 20+, pnpm 10).
- **Dev Sandbox:** Firefly III isolated on `http://localhost:18080`. Real Firefly container is strictly untouched.
- **Run Backend:** `uvicorn app.main:app --app-dir backend --reload --port 8000`
- **Run Frontend:** `pnpm --dir frontend dev` → `http://localhost:5173`
