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

- [x] **Milestone 13A / 13A.1 — Notifications, Discord `#notify`/`#chat` Split, Multi-Bubbles & Daily Thread (`v0.8.1`)**
  - Standalone `notifications/` (lazy `expired`, `done`/`dismissed`, 30d stats, `acknowledge_notification`); strict `#notify` silence & draft card routing; `agent/bubbles.py` (`|||`), `daily_rotation.py` (04:00 + 2h idle, 48h continuity); fixed timestamp echo, stale IDLE `next_event`, `BUG-010`/`011`.
- [x] **Milestone 13B-1 — Option B Context Guard, 5-Layer Memory, Diary Feedback, Reactions & L4 Dreaming**
  - Extracted `agent/context_blocks.py`; `proactive/context_guard.py` (Pomodoro + schedule + L1 rules); `schema_ddl_memory.py` (5-layer memory + `interaction_signals`); `diary/feedback.py`; `memory_consolidation/` (`auto_digest`, 4h cooldown, `user_explicit` guard).
- [x] **Milestone 13B-2 — `tools.py` Decompression, Two-Stage Safe Forget & Hash Tombstones, CRUD & Export**
  - Extracted `agent/finance_tools.py` & `core/locks.py` (`CONSOLIDATION_LOCK`); `forgotten_tombstones` / `forget_plans` (SHA-256 blocker); `/people` & `/policies` CRUD + Markdown `/export`; `MemoryDreamingPanel.tsx` & `ForgetMemoryModal.tsx`.
- [x] **Milestone 13C / 13C.1 — UX Fixes (`BUG-012`–`017`), Host Presence Agent, 20-20-20 Break Engine & `BREAK_COMPANION` (`v0.10.1`)**
  - Fixed `BUG-012`–`015` (zombie drafts, `\n\n` bubbles, portal drawer/modal); zero-dep `tools/presence_agent.py` (Win32 32-bit safe + macOS/Linux); `backend/app/presence/` dual-slot heartbeat tracker & health-first pause toggles; HoloCubic 5th state `BREAK_COMPANION` + `BreakPresencePanel.tsx`.
- [x] **Milestone 13C.2 — Hotfix (`v0.10.2`, BUG-018, BUG-019 & BUG-020)**
  - Presence-aware `proactive/context_guard.py`; `proactive/break_bridge.py` Worker persona bridge; `channels/discord/notify_dispatch.py` `#notify` Emoji ack; Firefly `get_transaction`/`update_transaction`, `PATCH /api/v1/finance/transactions/{tx_id}`, Agent `list_recent_transactions`/`update_transaction`.
- [x] **Milestone 13D — Unified AI Provider Pool & Five-Role Model Routing Hub (`v0.11.0`)**
  - Five-role routing (`chat`/`worker`/`embedding`/`vision`/`decision`), single-provider multi-model overrides, legacy key migration, `/api/v1/settings/model-roles` CRUD & per-role probes, `ModelRoleAssignmentCard.tsx`.
- [x] **Milestone 13D.1 — Deep Audit Fixes (`v0.11.1`, BUG-021 ~ BUG-028) & Safe Memory Cleanup**
  - **LLM & Proactive (`BUG-021`):** `llm/text_utils.py` (`<think>` strip, temp-400 retry, live chat probe), 60s worker timeout, empty-key fallback, active provider delete promotion, `proactive/helpers.py` (`last_llm_error` visibility, no `prompt_hint` chat pollution).
  - **Dreaming, Cleanup & Diary (`BUG-022`/`023`):** L1 `user_explicit` priority sort, `context_loader.py` (SOUL/L1/policies/people/manual diaries + bracket-safe truncate), `supersede_fact_keys`/`expires_at`, paused policy GC, `cleanup.py` (`POST /cleanup`), auto-digest default OFF + notification aggregation, `SimpleMarkdown.tsx` & Diary UI fixes.
  - **Concurrency & Guards (`BUG-024`~`028`):** Non-blocking `BreakTriggeredEvent` & truthful break stats, tombstone checks in `vector_index.py`/`hybrid_search.py`, per-conversation lock & orphan `tool_calls` repair, `EventBus` exception isolation, safe TZ & `done`-schedule exclusion.
- [x] **Milestone 14A — Multimodal Images & Batched PDF Reading (`v0.12.0`)**
  - **Infra & Schema:** `Pillow`/`pypdf`/`python-multipart` + frontend `pdf-lib`; Nginx `client_max_body_size 20M`; `data/attachments/` in `.gitignore`/`.dockerignore`; `message_attachments` table + 3 indexes.
  - **Option C Vision & Governance:** `llm/base.py` `Message.content_parts` + 60s vision timeout; `attachment_media.py`/`attachments.py`/`attachment_governance.py` (EXIF transpose `<=1600px`, pypdf hybrid text/scanned extract, 30d auto-purge w/ pin protection); `vision_bridge.py` (two-stage `[CATEGORY: ...]` + Fast Path HTTP 400 fallback + 10-chunk PDF merge).
  - **Tools, Reports, Discord & Minimal Web UI:** `pin_attachment`/`list_attachments` tools; `/api/v1/agent/attachments/*` (410 Gone on purged files); monthly report unpinned reminder; Discord `#chat` image/PDF intake; `pdfSplitter.ts`, `AttachmentTray.tsx`, `ChatMessageBubble.tsx` thumbnails & `📌` pin toggle.
- [x] **Milestone 14B / 14B.1 — Optional Decision Gates (`auto` System One + Chat JSON) & Flow Streamlining (`v0.13.1`)**
  - **Decompression & Dual Protocol:** Extracted `agent/sync_runner.py` & `agent/finance_schemas.py` (9-domain `TOOLS_BY_DOMAIN`); added `llm/factory.py` `is_role_configured` + 4.0s timeout, `llm/decision_client.py` (`/v1/systemone` + auto protocol resolver & probe), and `decision/systemone_adapter.py` (zero-output-token parallel `noul`/`score` gates + 404 auto-fallback).
  - **Gates, Negative Cache & M14A Polish:** `core/schedule_verdict_cache.py` (10m failure cooldown) + `ScheduleDeskVerdictRequestedEvent`; Gate 1 (`tool_selector.py` 5 hard locks, always-on `save_user_preference`, conditional recall & Firefly skip, mood `tone_hint`), Gate 2 (same-turn block + `>=0.90` forget guard), Gate 3 (`context_guard.py` + `presence/away_guard.py` O(1) cache); history attachment tags, Discord dedup, orphan cleanup, `feature_habits_enabled` filter & `DecisionGatePanel.tsx` protocol selector.
- [x] **Milestone 15A — Warm Companion UI Shell, Dot-Wave Canvas & Collapsible Sidebar (`v0.14.0`)**
  - **Pure Frontend Redesign (Zero Backend Diff):** Dual warm theme tokens (`#EFEAE0`/`#FFFDF9`/`#D97757` light, `#151311`/`#211E1B`/`#E88D6D` dark) w/ `localStorage` persistence; pure MIT `<canvas>` `AmbientDotWave.tsx` (ripple trail + idle 0% CPU); borderless collapsible `Sidebar.tsx` + Portal `SidebarTooltip.tsx` + `CompanionAvatarButton.tsx` (external WebP slot w/ warm gradient fallback & wiggling bell badge); removed `Navbar.tsx`, moved theme switch & Cubic Live to `SettingsAppearanceBar.tsx`, harmonized page surfaces.
- [x] **Milestone 15B-1 — Watercolor Wash, Click Ripple, Shared Interactive Card & Bento Dashboard (`v0.14.1`)**
  - **Backend + Frontend:** Added `finance/series.py` & `FinanceSummaryResponse.daily_series` (timezone-aware daily/cumulative totals w/ `None` future days, zero extra Firefly HTTP calls); upgraded `AmbientDotWave.tsx` w/ dual-theme watercolor wash & `pointerdown` ripples; built shared `WarmInteractiveCard.tsx` (Plan 3 frosted dashed card + cursor edge shadow lift); rebuilt `DashboardPage.tsx` 12-col Bento w/ persisted `[每日|累計|分類]` `FinanceOverviewCard.tsx`/`FinanceChartView.tsx`, warm `QuickExpenseForm`/`RecentTransactionsCard`, top-right `VirtualCubicFrame`, `DashboardTodoCard.tsx`; removed unused `CategoryDonutCard.tsx`.
- [x] **Milestone 15B-1.1 — Slim Scrollbars, Recharts Focus Fix, 100% Density & Cross-Layer Card Ripple (`v0.14.2`)**
  - **Pure Frontend Polish:** Warm 6px rounded scrollbars (`index.css`), removed Recharts `:focus` black ring, softened `VirtualCubicFrame` charcoal shell (`#1B1917`), balanced `RecentTransactionsCard` w/ sage green, lowered Bento split to `lg:grid-cols-12` + compact 100% single-screen spacing, added cross-layer soft watercolor click ripple to `WarmInteractiveCard.tsx` w/ interactive-element guard.
- [x] **Milestone 15B-1.2 — Global `WarmSelect`, Spinner/Scrollbar Fix & Dashboard Todo Dates (`v0.14.3`)**
  - **Pure Frontend Control Upgrade:** Built accessible portal `WarmSelect.tsx` (auto flip, grouping, search, keyboard nav) and replaced all 21 native `<select>` across 10 files; hid number input spinners & isolated Firefox `@supports` scrollbar rule to eliminate Chrome 121+ scrollbar triangles; swapped expense/income arrow colors in `RecentTransactionsCard.tsx`; widened Bento right column (`8/4`) and added two-line due-date & overdue display in `DashboardTodoCard.tsx`.

## Key Decisions & Reminders

- **Environment:** Conda `wasat` (Python 3.11, Node.js 20+, pnpm 10).
- **Dev Sandbox:** Firefly III isolated on `http://localhost:18080`. Real Firefly container is strictly untouched.
- **Run Backend:** `uvicorn app.main:app --app-dir backend --reload --port 8000`
- **Run Frontend:** `pnpm --dir frontend dev` → `http://localhost:5173`
