# W.A.S.A.T. Development Progress

> **Purpose:** Ultra-compact checkpoint for OpenClaw / contributors to resume context across sessions or Windows ↔ WSL switches with minimal token usage. Keep this file under 60 lines.

## Milestone Status

- [x] **Phase 1 MVP (Milestones 0 – 6.1, v0.1.1)**
  - Core DB (SQLite WAL + FTS5), Firefly III adapter, APScheduler + 1s Pomodoro, `/ws/cubic`, Dual-Track LLM (`openai` + lazy `litellm`), HITL accounting, React Dashboard & Virtual Cubic, Docker Compose.

## Phase 2A — Companion Channels, Proactive Companion, Habits & Sync

- [x] **Milestones 7 – 11B (`v0.6.1`–`v0.7.0`) — Habits, Proactive, Discord, Google Two-Way Sync, Diary, Reports & Semantic Vector Memory**
  - `habits/` heatmap/ISO-weekly/`end_date`; Firefly CRUD & Discord 6 slash cmds; `diary/` FTS5 & `reports/` monthly letter; Google two-way sync w/ anti-loop; `memory_embeddings` (`sqlite-vec` + cosine fallback, RRF $k=60$ hybrid auto-recall).

## Phase 2.5 — Companion Experience & Channel Decoupling

- [x] **Milestone 13A / 13A.1 — Notifications, Discord `#notify`/`#chat` Split, Multi-Bubbles & Daily Thread (`v0.8.1`)**
  - Standalone `notifications/` (lazy `expired`, `done`/`dismissed`, 30d stats, `acknowledge_notification`); strict `#notify` silence & draft card routing; `agent/bubbles.py` (`|||`), `daily_rotation.py` (04:00 + 2h idle, 48h continuity); fixed timestamp echo, stale IDLE `next_event`, `BUG-010`/`011`.
- [x] **Milestone 13B-1 / 13B-2 — Context Guard, 5-Layer Memory, L4 Dreaming & Two-Stage Safe Forget**
  - `agent/context_blocks.py`, `proactive/context_guard.py`, `schema_ddl_memory.py`, `diary/feedback.py`, `memory_consolidation/` (`auto_digest`, 4h cooldown, `user_explicit` guard); `agent/finance_tools.py` & `core/locks.py` (`CONSOLIDATION_LOCK`); `forgotten_tombstones` / `forget_plans`, `/people` & `/policies` CRUD + `/export`.
- [x] **Milestone 13C / 13C.1 / 13C.2 — Presence Agent, 20-20-20 Break Engine & Hotfixes (`v0.10.2`, `BUG-012`–`020`)**
  - Fixed `BUG-012`–`015`; zero-dep `tools/presence_agent.py` + `backend/app/presence/` dual-slot tracker & `BREAK_COMPANION`; presence-aware `context_guard.py`, `proactive/break_bridge.py`, `#notify` Emoji ack, Firefly `PATCH /finance/transactions/{tx_id}` & `update_transaction`.
- [x] **Milestone 13D / 13D.1 — Five-Role Model Hub & Deep Audit Fixes (`v0.11.1`, `BUG-021`–`028`)**
  - Five-role routing (`chat`/`worker`/`embedding`/`vision`/`decision`), `/settings/model-roles` CRUD & probes; `llm/text_utils.py` (`<think>` strip, temp-400 retry), 60s worker timeout, `context_loader.py`, `/cleanup` dedupe, non-blocking `BreakTriggeredEvent`, tombstone vector/hybrid guards & orphan `tool_calls` repair.
- [x] **Milestone 14A — Multimodal Images & Batched PDF Reading (`v0.12.0`)**
  - `Pillow`/`pypdf`/`python-multipart` + `pdf-lib`; Nginx `20M`; `message_attachments` (30d purge + pin protection); Option C `vision_bridge.py` (`[CATEGORY: ...]`, Fast Path 400 fallback, 10-chunk PDF merge); `pin_attachment`/`list_attachments`, Discord intake, `AttachmentTray.tsx` & `ChatMessageBubble.tsx` thumbnails.
- [x] **Milestone 14B / 14B.1 — Optional Decision Gates (`auto` System One + Chat JSON, `v0.13.1`)**
  - `agent/sync_runner.py` & `finance_schemas.py` (9-domain `TOOLS_BY_DOMAIN`), `llm/decision_client.py` (`/v1/systemone` + probe) & `systemone_adapter.py`; `schedule_verdict_cache.py` (10m negative cache), Gate 1 (5 hard locks, `save_user_preference`), Gate 2 (`>=0.90` forget guard), Gate 3 (`context_guard` + `away_guard`).
- [x] **Milestone 15A – 15B-3 — Warm Companion UI, Bento Dashboard, `WarmSelect` & EventBus Sync (`v0.14.0`–`v0.15.2`)**
  - Dual warm theme, `AmbientDotWave.tsx`, collapsible `Sidebar.tsx`, `WarmInteractiveCard.tsx`, portal `WarmSelect.tsx`, `finance/series.py` 8/4 Bento Dashboard; EventBus reminder-schedule sync (`sync_hooks.py`), removed duplicate 90m hydration rule, 2-category `SettingsPage` & `start-wasat.bat`/`stop-wasat.bat`.
- [x] **Milestone 15C-1 – 15D-2 (`v0.15.0`–`v0.17.1`) — 2.5D Iki Engine, Gate 4 & Multi-Persona Memory Isolation**
  - `@ikijs/engine@0.17.0` + `ikiRuntime.ts`, `IkiAvatarCanvas.tsx`, `FloatingCompanionStage.tsx`, Gate 4 (`avatar_director.py`), `send_attachment`, 10-file cap; 4-table migration (`personas.avatar_pack_id`, `conversations`/`interaction_signals.persona_id`, `relationship_policies` `UNIQUE(persona_id, policy_key)`), Option-A daily threads, handoff & dual-track L4 dreaming.
- [x] **Milestone 15E / 15E.1 (`v0.18.0`–`v0.18.1`) — Official Twins, Portrait Framing, Life Events & L1 Hygiene**
  - `official/{castor,pollux}.iki` (`assets-twins-v1` downloader, CC BY-NC-SA 4.0) + `.meta.json`; `ikiFraming.ts` (`1200x1800` portrait + `>=320px` supersampling), `HabitStatsGrid.tsx`, `avatarLifeEvents.ts`, `persona_presets.py` (`CORE_TOOL_SAFETY_GUARD_MD`, `/presets/official-twins`, Gate 4 28-expr) & `core/l1_hygiene.py`.
- [x] **Milestone 15E.2 (`v0.18.2`) — Full-Stack Stability Audit, Web/Discord Dual-Mode & Sync Fixes (`BUG-029`–`037`)**
  - Fixed `Sidebar z-30` vs docked `z-20`/chat `z-[35]` bell stacking, 1080p integer-snapped `FloatingCompanionStage` pill, Web-only `break_bridge` (`discord_push`) + `BreakCompanionToast.tsx` + decoupled toast/Pomodoro TTL (`hub_helpers.py`), new-chat 2-line race & SSE EOF/90s reasoning timeout + cached `IkiModel`/WebGL restore, Google Tasks `T00:00Z` time preservation & `useAgentExternalSync.ts`.
- [x] **Milestone 15E.3 (`v0.18.3`) — Web Discord-Style Reply Toolbar & Dual-End Quoted Replies**
  - Added unified `agent/reply_context.py` (`resolve_web_reply_prefix`, nested quote strip, attachment fallback, 6h pending `notification_id` auto-link) & `channels/discord/reply_context.py` (`resolved`/`fetch_message` fallback, `#chat` `notification_id` cache); built Web `replyQuoteParser.ts`, `ReplyContextBar.tsx`, portal `BubbleContextMenu.tsx`, hover `↩`/`📋` toolbar & warm quote cards across split/attachment bubbles (`loop.py` untouched).
- [x] **Milestone 15E.4 (`v0.18.4`) — Minimalist Chat/Diary Overhaul, Warm Pickers, Search Jump & Worker Maintenance**
  - Added `conversations.is_pinned` migration & pinned-first ordering + portal `⋮` `ConversationItemMenu.tsx`; merged Diary into single left sidebar (`useAgentDiary.ts`, `DiarySidebar.tsx`, `DiaryWorkspace.tsx` w/ L/R collapse & `diary-stage` floating avatar); replaced all native date/month inputs w/ `WarmMonthPicker.tsx` & `WarmDatePicker.tsx`; click-to-edit warm memory cards/modals, `MemorySearchTab.tsx` loading + jump highlight, minimalist `PersonaTabList.tsx`, and moved maintenance to `MemoryMaintenancePanel.tsx` under Settings → Worker.
- [x] **Milestone 15F-1 (`v0.19.0`) — Backend Humanization Core, Inner Tool Memos, History Compression & `tool_receipts`**
  - Pure-backend zero-migration humanization: `agent/tool_receipts.py` (`ToolReceipt`, `build_tool_receipt`, `format_tool_result_for_llm` inner memos preserving warnings/errors & query facts), `agent/history_compress.py` (single-line compression of older `role="tool"` turns preserving recent 2 & `tool_call_id` pairing + `describe_elapsed_gap`), SSE `event: tool_receipts` + `ChatResponse.tool_receipts`, Anti-Slop + post-tool bubble pacing + twin Few-Shot (`context_blocks.py`, `persona.py`, `persona_presets.py`) & `Conversation Pace` injection (`192 passed`).
- [x] **Milestone 15F-2 (`v0.19.1`) — Tool Receipt Pills, Web Staggered Reveal, Discord Burst Debounce & `react_only`**
  - Zero-migration historical `tool_receipts` reconstruction (`agent/conversations.py`); Web `ToolReceiptPills.tsx`, `bubbleSplitter.ts` (aligned w/ `bubbles.py`), `useStaggeredBubbleReveal.ts` + `styles/bubbleReveal.css` (live replies only, `<=1200ms`, reduced-motion safe); Discord `debounce.py` burst merger + `decision/react_gate.py` / `agent/react_only.py` (5 `<1ms` safety locks + System One/Chat JSON/whitelist) + `DiscordRhythmControls.tsx` (`197 passed`).
- [x] **Milestone 15F-3 (`v0.19.2`) — Memory Impression, Auto-Recall Linkage, Weekly Life Dreaming & 3-Tier Dynamic Sampling**
  - Zero-migration: `agent/recall_format.py` (gentle 30d half-life decay w/ `0.78` floor & natural relative time) + L1 Chinese topic grouping (`agent/memory.py`) + semantic toggle Auto-Recall linkage (`semantic_config.py`, `SemanticMemoryPanel.tsx`); `memory_consolidation/weekly_life.py` (ISO-week 04:00 cursor, 7d Pomodoro/schedule/habits & 3s fail-open multi-currency Firefly); `llm/sampling.py` (3-tier sampling + HTTP 400 capability cache + Mock-safe forwarding) (`202 passed`).
- [x] **Milestone 15F-4A / 15F-4B (`v0.19.3`–`v0.19.4`) — Living Companion Full-Stack: Open-Loops, Opportunistic Care, Mood Residue & 0-Token Lorebook**
  - Backend (`v0.19.3`, `206 passed`): `core/schema_ddl_living.py` (3 tables, no hard FK), `agent/open_loops.py` (+ Track-A Dreamer & Safe Forget), `proactive/open_loop_care.py` (5-gate 23m poll, 18h/3h cooldown), `agent/persona_state.py`, `agent/lorebook.py`, `living_context.py` & `living_router.py` (`loop.py` 296L); Frontend (`v0.19.4`): `api/livingCompanion.ts`, `useAvatarStore.ts` 2.5s debounced `mood-ping`, `OpenLoopsSection`/`OpenLoopModal` + mood pill in `MemoryDreamingPanel`, `PersonaLorebookPanel`/`LorebookEditModal` tab in `PersonaEditorModal`, opportunistic care toggle in `ProactiveCompanionPanel`.
- [x] **Milestone 15F-5A / 15F-5B (`v0.20.0`–`v0.20.1`) — Web Radar (Lv.0–2), Prompt Firewall, Dynamic Interests & Implicit Task Fix**: `web_radar/{firewall,providers,reader,interests,shared_topics,router,interest_router}.py`, `agent/web_tools.py`, Lock 6 fix, `interest_seeds`/`shared_topics`, Track-A `interest_sync.py`, `proactive/{interest_share,interest_feedback}.py`, `WebRadarPanel`/`WebInterestSeedsSection` (`217 passed`).
- [x] **Milestone 15F-5C – 15F-5C.2 (`v0.20.2`–`v0.20.4`) — Stickers, `send_sticker`, Discord Native GIFs & Animated Frame Extraction**: `stickers/` (EMA, GIPHY/Klipy `/test-online`), `meme_sticker` Vision + Safe Forget, `send_sticker` (Lock 8), Discord `gif_preview.py`/`sticker_intake.py` & animated GIF/APNG/WebP representative frame (`attachment_media.py`, `230 passed`).
- [x] **Milestone 15F-5C.3 (`v0.20.5`) — Bubble Overflow, Quote URLs, Single-Line Diary Bar, Left L2 Search & Relaxed Share Cap**: Hardened chat bubble overflow & `[GIF 動圖]`/`https://<host>/…` quotes; single-line `DiaryWorkspace` bar + compact `WarmDatePicker`; left-sidebar L2 search (`useSidebarMemorySearch.ts`) & 3-tab `AgentMemoryPanel`; simplified `WebRadarPanel`/`StickerSettingsPanel`; `weekly_share_cap` `0..50` (`231 passed`).
- [x] **Milestone 15F-5C.4 (`v0.20.6`) — Pure Frontend Polish & Unified Proactive/Presence Panel**: Fixed `WarmSelect` custom-width override & `DiaryWorkspace` mood select clipping; multi-line `MemoryDreamingPanel` mood/life-slice card; single-line proactive rules + portal `ProactiveRuleModal.tsx`; merged Proactive & Break Presence into unified `ProactiveCompanionPanel.tsx` + `usePresenceLiveStatus.ts` + `BreakAdvancedSection.tsx`.
- [x] **Milestone 15F-5C.5 (`v0.20.7`) — Pure Frontend Minimalist Role Panels & 5 Bilingual Plain-Language Guides**: Added 5 bilingual `docs/guides/{zh-TW,en}/role-{chat,worker,embedding,vision,decision}.md` + `BookOpen` triggers on each role row & AI Providers header (`GuideDocModal`); streamlined `FeatureModulesPanel`, `MemoryMaintenancePanel`, `SemanticMemoryPanel`, `SemanticMemoryActionsBar`, `VisionRolePanel` (w/ 30d cleanup), & `DecisionGatePanel` to warm single-line rows (`0` cool-blue/purple classes).

## Key Decisions & Reminders

- **Environment:** Conda `wasat` (Python 3.11, Node.js 20+, pnpm 10).
- **Dev Sandbox:** Firefly III isolated on `http://localhost:18080`. Real Firefly container is strictly untouched.
- **Run Backend:** `uvicorn app.main:app --app-dir backend --reload --port 8000`
- **Run Frontend:** `pnpm --dir frontend dev` → `http://localhost:5173`
