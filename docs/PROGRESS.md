# W.A.S.A.T. Development Progress

> **Purpose:** Ultra-compact checkpoint for OpenClaw / contributors to resume context across sessions or Windows ↔ WSL switches with minimal token usage. Keep this file under 60 lines.

## Milestone Status

- [x] **Phase 1 MVP (Milestones 0 – 6.1, v0.1.1)**
  - Core DB (SQLite WAL + FTS5), Firefly III adapter, APScheduler + 1s Pomodoro, `/ws/cubic`, Dual-Track LLM (`openai` + lazy `litellm`), HITL accounting, React Dashboard & Virtual Cubic, Docker Compose.

## Phase 2A — Companion Channels, Proactive Companion, Habits & Sync

- [x] **Milestone 7 — GitHub-Style Habit Tracker & Heatmap (`habits/`)**
  - `habits` & `habit_logs` tables, IANA timezone check-ins, Streak & 365-day SVG heatmap, `HabitLoggedEvent`, Agent habit tools, `HabitsPage.tsx`.
- [x] **Milestone 8.1 — Firefly Categories/Tags, Cash Destination & L1 Hygiene (`finance/`, `agent/`)**
  - `list_categories`/`list_tags`; `tags_json` in drafts; withdrawal Cash account default; L1 inline edit/delete.
- [x] **Milestone 9 & 9.1 — Discord Bot & Channel Enhancements (`channels/discord/`, `habits/`, `finance/`)**
  - Multi-draft collecting per turn; `conversation_id` isolation; asset account currency inheritance; habit `end_date`; `/help` slash command.
- [x] **Milestone 10 & 10.1 — Reminder Personification & Google Calendar/Tasks Push (`proactive/`, `integrations/google/`)**
  - Reminder personification via Worker LLM; Google OAuth 2.0; Calendar v3 & Tasks v1 one-way push.
- [x] **Milestone 11A & 11.1 — Agent Sync, Weekly Habits, Diary Module, Monthly Reports & Sliding Window Fix**
  - `synced_providers`; weekly ISO habits; `diary/` module; `reports/` monthly letter; dynamic sliding window `DESC LIMIT 40`.
- [x] **Milestone 12 & 12.1 — Loop Splitting, Schedule Tools, Google Two-Way Sync & Hotfix BUG-006 ~ BUG-009 (`v0.6.1`)**
  - Split `history.py`/`timeline.py`/`pull_helpers.py`; `UserRepliedEvent` toast clear; `schedule_tools.py` CRUD; Google incremental pull with anti-loop; UTC wall-clock Pomodoro; LLM `[MM/DD HH:MM]` history timestamps; `substr` date query & zeroed todo/all-day duration.
- [x] **Milestone 11B — Optional Semantic Vector Memory (L2 Hybrid Search & Auto-Recall Top-3)**
  - **Core & Client:** Enabled `sqlite-vec>=0.1.6` in `requirements-optional.txt`; added `memory_embeddings` table + indexes and `MemoryIndexRequestedEvent` / `MemoryDeleteRequestedEvent`; added pure `httpx` `llm/embedding_client.py` (`embed_texts`, `pack_vector`/`unpack_vector`, `cosine_similarity`, local keyless support).
  - **Dual-Engine & Hybrid RRF:** Added `agent/{semantic_schemas,semantic_config,vector_index,vector_memory,hybrid_search,semantic_router}.py`; dual-mode (`provider` / `custom`) with strict Fernet key mask protection; `sqlite-vec` C extension detection with `python-cosine` fallback; non-blocking isolated-connection EventBus indexing (`diary/` decoupled via EventBus); RRF ($k=60$) hybrid search across chats & diaries; toggleable Top-K auto-recall excluding recent 40 messages.
  - **Frontend:** Added `api/semanticMemory.ts`, `SemanticMemoryPanel.tsx` (+ `SemanticMemoryConfigFields.tsx`, `SemanticMemoryActionsBar.tsx`) in `SettingsPage.tsx`, and source/match/similarity badges in `AgentMemoryPanel.tsx`.
  - **Verified:** `ruff check` (0 errors), `pytest` (85 passed), `tsc --noEmit` (0 errors), `pnpm build` (0 errors), `main.py` 67L, all source files <= 300L.

## Key Decisions & Reminders

- **Environment:** Conda `wasat` (Python 3.11, Node.js 20+, pnpm 10).
- **Dev Sandbox:** Firefly III isolated on `http://localhost:18080`. Real Firefly container is strictly untouched.
- **Run Backend:** `uvicorn app.main:app --app-dir backend --reload --port 8000`
- **Run Frontend:** `pnpm --dir frontend dev` → `http://localhost:5173`
