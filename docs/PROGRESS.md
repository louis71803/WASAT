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
- [x] **Milestone 15A – 15B-2 — Warm Companion UI Shell, Bento Dashboard, `WarmSelect` & Full-Site Unification (`v0.14.0`–`v0.14.4`)**
  - Dual warm theme tokens, `AmbientDotWave.tsx` (watercolor wash + click ripples), collapsible `Sidebar.tsx` + `WarmInteractiveCard.tsx` + portal `WarmSelect.tsx`; `finance/series.py` `daily_series` + 8/4 Bento Dashboard w/ `TransactionEditModal`/`TodoEditModal` & `warmChartTheme.ts`; unified all pages & settings panels.
- [x] **Milestone 15C-1 / 15C-1.1 — Multi-Character Avatar Packs, 3-Layer Eye Tracking, 19-Mood State Machine & Zero-Flicker Hotfix (`v0.15.0`–`v0.15.1`)**
  - **Pure Frontend & Infra (Zero `backend/app/` Diff):** `official/` (tracked) & `custom/` (`.gitignore`-isolated, Docker-included w/ bidirectional guard in `test_repo_ignore_rules.py`) + Vite auto-scan (`vite-plugins/avatarCatalog.ts` w/ resolved `publicDir`) + Nginx `no-cache` for `catalog.json`/`manifest.json`; `avatarAssets.ts` strong-ref `decodedImageCache` + full-pack `img.decode()`; `useAvatarStore.ts` 19-mood priority & poke easter egg; 60fps `CompanionAvatar.tsx` (DOM-resident 3-layer + `z-30` instant same-frame blink, `decoding="sync"`, zero flicker); `CompanionAvatarButton`, `App`/`Agent`/`Habits`/`QuickExpense` & `AvatarPreviewPanel.tsx`.
- [x] **Milestone 15B-3 — UX Polish, EventBus Reminder-Schedule Sync, Hydration Cleanup, Settings Overhaul & Win Launchers (`v0.15.2`)**
  - Isolated `CompanionAvatar` blink stacking context (`isolate`) + `z-40` bell badge; pure-EventBus bidirectional sync (`notifications/sync_hooks.py` ↔ `scheduler/sync_hooks.py`, zero cross-imports); removed duplicate 90m `hydration` default rule + one-time DB migration; overhauled `SettingsPage` into 2-category warm accordions & plain-language copy; added `start-wasat.bat`, `stop-wasat.bat` & `tools/setup-presence-autostart.bat`.
- [x] **Milestone 15C-Iki-1 – 15C-Iki-3.1 — `zeikar/iki` 2.5D Engine, Gate 4 Director, Assistant Attachments, Pure Chat & Multi-File 400 Hotfix (`v0.16.3`)**
  - `@ikijs/engine@0.17.0` + `ikiRuntime.ts` Fail-Open, `.iki`-only `avatarCatalog.ts`, `IkiAvatarCanvas.tsx` (299L), `FloatingCompanionStage.tsx`, Gate 4 (`avatar_director.py` + SSE `avatar_cue`); `message_attachment_refs`, `send_attachment`, pure-chat collapsible panes, `PomodoroAvatarRing.tsx`, 10-attachment mixed cap (`>4` img batched vision & 24k budget), 50k msg cap & friendly 400 copy.
- [x] **Milestone 15D-1 / 15D-2 — Multi-Persona Memory Layering, `.iki` Avatar Binding & Dreaming Isolation (`v0.17.0`–`v0.17.1`)**
  - **Backend (`v0.17.0`):** Decompressed 7 files (`core/migrations.py`, `agent/{continuity,history_sanitize}.py`, `discord/reactions.py`, `memory_consolidation/{policy_store,dreamer_policies}.py`; `loop.py` 296L); lossless 4-table migration (`personas.avatar_pack_id`, `conversations`/`interaction_signals.persona_id`, rebuilt `relationship_policies` `UNIQUE(persona_id, policy_key)` w/o SQL FK); Option-A daily threads, anti-mimicry handoff, old-thread & proactive/report `persona_id` lock, 3-tuple Discord reactions, L2 speaker tags & dual-track L4 dreaming. **Frontend (`v0.17.1`):** Decompressed `api/agentStream.ts`, `Persona{ListSidebar,EditorForm,AvatarBindField}.tsx`, `AgentChatHeader.tsx`, `PersonaQuickSwitcher.tsx`, `usePersonaSwitch.ts`, `Memory{DreamingHeaderCard,CleanupBox}.tsx`; zero-conflict `.iki` binding, quick switcher, old-thread lock pill, sidebar badges, L2 speaker tags & per-persona dreaming policies (0 diff on `IkiAvatarCanvas`/`useAvatarStore`/`AvatarPreviewPanel`/`App`).

## Key Decisions & Reminders

- **Environment:** Conda `wasat` (Python 3.11, Node.js 20+, pnpm 10).
- **Dev Sandbox:** Firefly III isolated on `http://localhost:18080`. Real Firefly container is strictly untouched.
- **Run Backend:** `uvicorn app.main:app --app-dir backend --reload --port 8000`
- **Run Frontend:** `pnpm --dir frontend dev` → `http://localhost:5173`
