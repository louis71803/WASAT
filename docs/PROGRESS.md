# W.A.S.A.T. Development Progress

> **Purpose:** Ultra-compact checkpoint for OpenClaw / contributors to resume context across sessions or Windows ↔ WSL switches with minimal token usage. Keep this file under 60 lines.

## Milestone Status

- [x] **Phase 1 MVP (Milestones 0 – 6.1, `v0.1.1`)**: Core DB (SQLite WAL + FTS5), Firefly III adapter, APScheduler + 1s Pomodoro, `/ws/cubic`, Dual-Track LLM (`openai` + lazy `litellm`), HITL accounting, React Dashboard & Virtual Cubic, Docker Compose.

## Phase 2A — Companion Channels, Proactive Companion, Habits & Sync

- [x] **Milestones 7 – 11B (`v0.6.1`–`v0.7.0`)**: `habits/` heatmap/ISO-weekly/`end_date`; Firefly CRUD & Discord 6 slash cmds; `diary/` FTS5 & `reports/` monthly letter; Google two-way sync w/ anti-loop; `memory_embeddings` (`sqlite-vec` + cosine fallback, RRF $k=60$ hybrid auto-recall).

## Phase 2.5 — Companion Experience & Channel Decoupling

- [x] **Milestones 13A – 13B-2 (`v0.8.1`–`v0.9.x`) — Notifications, `#notify`/`#chat` Split, 5-Layer Memory, L4 Dreaming & Safe Forget**: `notifications/`, `agent/bubbles.py`, `daily_rotation.py`, `context_blocks.py`, `context_guard.py`, `memory_consolidation/`, `forgotten_tombstones`/`forget_plans`, `/people` & `/policies` CRUD + `/export`.
- [x] **Milestones 13C – 13D.1 (`v0.10.2`–`v0.11.1`, `BUG-012`–`028`) — Presence Break Engine & Five-Role Model Hub**: `tools/presence_agent.py` + `presence/` 20-20-20 tracker & `break_bridge.py`, Firefly `PATCH` update; five-role routing (`chat`/`worker`/`embedding`/`vision`/`decision`), `llm/text_utils.py`, tombstone vector guards & orphan `tool_calls` repair.
- [x] **Milestones 14A – 14B.1 (`v0.12.0`–`v0.13.1`) — Multimodal PDF/Vision & Optional Decision Gates**: `message_attachments` (30d purge + pin), Option C `vision_bridge.py`, 10-chunk PDF merge, `AttachmentTray.tsx`; 9-domain `TOOLS_BY_DOMAIN`, `decision_client.py` (`/v1/systemone` + Chat JSON), Gates 1–3 (`schedule_verdict_cache.py`, `away_guard`).
- [x] **Milestones 15A – 15D-2 (`v0.14.0`–`v0.17.1`) — Warm UI, Bento Dashboard, 2.5D Iki Engine & Multi-Persona Isolation**: Dual warm theme, `WarmSelect.tsx`, Bento Dashboard, EventBus `sync_hooks.py`; `@ikijs/engine@0.17.0`, `IkiAvatarCanvas.tsx`, `FloatingCompanionStage.tsx`, Gate 4 (`avatar_director.py`), 4-table persona isolation & dual-track L4 dreaming.
- [x] **Milestones 15E – 15E.2 (`v0.18.0`–`v0.18.2`, `BUG-029`–`037`) — Official Twins, Portrait Framing & Full-Stack Stability**: `official/{castor,pollux}.iki`, `ikiFraming.ts`, `avatarLifeEvents.ts`, `CORE_TOOL_SAFETY_GUARD_MD`, `l1_hygiene.py`; z-index/docking fixes, Web-only `BreakCompanionToast.tsx`, SSE EOF/90s reasoning timeout, Google Tasks time preservation.
- [x] **Milestone 15E.3 (`v0.18.3`) — Web Discord-Style Reply Toolbar & Dual-End Quoted Replies**: `agent/reply_context.py`, `channels/discord/reply_context.py`, `replyQuoteParser.ts`, `ReplyContextBar.tsx`, portal `BubbleContextMenu.tsx`, hover `↩`/`📋` toolbar & warm quote cards.
- [x] **Milestone 15E.4 (`v0.18.4`) — Minimalist Chat/Diary Overhaul, Warm Pickers, Search Jump & Worker Maintenance**: `conversations.is_pinned` + `ConversationItemMenu.tsx`; merged Diary (`useAgentDiary.ts`, `DiarySidebar.tsx`, `DiaryWorkspace.tsx`); `WarmMonthPicker`/`WarmDatePicker`; `MemorySearchTab.tsx` jump highlight & `MemoryMaintenancePanel.tsx`.
- [x] **Milestone 15F-1 (`v0.19.0`) — Backend Humanization Core, Inner Tool Memos, History Compression & `tool_receipts`**: `agent/tool_receipts.py`, `agent/history_compress.py`, SSE `event: tool_receipts`, Anti-Slop + post-tool bubble pacing + twin Few-Shot & `Conversation Pace` (`192 passed`).
- [x] **Milestone 15F-2 (`v0.19.1`) — Tool Receipt Pills, Web Staggered Reveal, Discord Burst Debounce & `react_only`**: Historical `tool_receipts` reconstruction; `ToolReceiptPills.tsx`, `bubbleSplitter.ts`, `useStaggeredBubbleReveal.ts`; Discord `debounce.py`, `decision/react_gate.py`/`react_only.py` & `DiscordRhythmControls.tsx` (`197 passed`).
- [x] **Milestone 15F-3 (`v0.19.2`) — Memory Impression, Auto-Recall Linkage, Weekly Life Dreaming & 3-Tier Dynamic Sampling**: `agent/recall_format.py`, L1 topic grouping, `semantic_config.py`, `weekly_life.py` & `llm/sampling.py` (`202 passed`).
- [x] **Milestone 15F-4A / 15F-4B (`v0.19.3`–`v0.19.4`) — Living Companion Full-Stack**: `schema_ddl_living.py`, `open_loops.py`, `open_loop_care.py`, `persona_state.py`, `lorebook.py`, `living_router.py` (`206 passed`); `api/livingCompanion.ts`, `useAvatarStore.ts` `mood-ping`, `OpenLoopsSection`, `PersonaLorebookPanel` & opportunistic care toggle.
- [x] **Milestone 15F-5A / 15F-5B (`v0.20.0`–`v0.20.1`) — Web Radar (Lv.0–2), Prompt Firewall, Dynamic Interests & Implicit Task Fix**: `web_radar/{firewall,providers,reader,interests,shared_topics,router,interest_router}.py`, `agent/web_tools.py`, Lock 6 fix, `interest_seeds`/`shared_topics`, `interest_sync.py`, `proactive/{interest_share,interest_feedback}.py`, `WebRadarPanel`/`WebInterestSeedsSection` (`217 passed`).
- [x] **Milestone 15F-5C – 15F-5C.2 (`v0.20.2`–`v0.20.4`) — Stickers, `send_sticker`, Discord Native GIFs & Animated Frame Extraction**: `stickers/` (EMA, GIPHY/Klipy `/test-online`), `meme_sticker` Vision + Safe Forget, `send_sticker` (Lock 8), Discord `gif_preview.py`/`sticker_intake.py` & animated GIF/APNG/WebP representative frame (`attachment_media.py`, `230 passed`).
- [x] **Milestone 15F-5C.3 (`v0.20.5`) — Bubble Overflow, Quote URLs, Single-Line Diary Bar, Left L2 Search & Relaxed Share Cap**: Hardened chat bubble overflow & `[GIF 動圖]`/`https://<host>/…` quotes; single-line `DiaryWorkspace` bar + compact `WarmDatePicker`; left-sidebar L2 search (`useSidebarMemorySearch.ts`) & 3-tab `AgentMemoryPanel`; `weekly_share_cap` `0..50` (`231 passed`).
- [x] **Milestone 15F-5C.4 (`v0.20.6`) — Pure Frontend Polish & Unified Proactive/Presence Panel**: Fixed `WarmSelect` custom-width override & `DiaryWorkspace` mood select clipping; multi-line `MemoryDreamingPanel` card; single-line proactive rules + `ProactiveRuleModal.tsx`; merged Proactive & Break Presence into `ProactiveCompanionPanel.tsx` + `usePresenceLiveStatus.ts` + `BreakAdvancedSection.tsx`.
- [x] **Milestone 15F-5C.5 (`v0.20.7`) — Pure Frontend Minimalist Role Panels & 5 Bilingual Plain-Language Guides**: Added 5 bilingual `docs/guides/{zh-TW,en}/role-{chat,worker,embedding,vision,decision}.md` + `BookOpen` triggers (`GuideDocModal`); streamlined `FeatureModulesPanel`, `MemoryMaintenancePanel`, `SemanticMemoryPanel`, `SemanticMemoryActionsBar`, `VisionRolePanel`, & `DecisionGatePanel` (`0` cool-blue/purple classes).
- [x] **Milestone 15F-5C.6 (`v0.20.8`) — Pure Frontend Minimalist Secondary Drawers for Web Radar & Stickers**: Added `compact` secondary mode to `SettingsAccordionItem.tsx`; converged `WebRadarPanel.tsx` & `WebInterestSeedsSection.tsx` into top core connection form + 2 default-collapsed warm drawers (`自訂 RSS 訂閱網址`, `空檔主動分享與興趣清單`); removed duplicate inner EMA box in `StickerSettingsPanel.tsx`, extracted `StickerOnlineGifDrawer.tsx` & converged online GIF config + lazy-mounted `StickerLibraryGrid.tsx` (`我的梗圖庫`) into 2 default-collapsed warm drawers.

## Key Decisions & Reminders

- **Environment:** Conda `wasat` (Python 3.11, Node.js 20+, pnpm 10).
- **Dev Sandbox:** Firefly III isolated on `http://localhost:18080`. Real Firefly container is strictly untouched.
- **Run Backend:** `uvicorn app.main:app --app-dir backend --reload --port 8000`
- **Run Frontend:** `pnpm --dir frontend dev` → `http://localhost:5173`
