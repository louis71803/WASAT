[English](../en/ai-models-setup.md) | [繁體中文](../zh-TW/ai-models-setup.md) · [← Back to README](../../../README.md)

# AI Models, Five-Role Routing Hub, Multimodal & Optional Decision Gate Guide

W.A.S.A.T. separates **AI provider connections** from **functional model roles**. Instead of pasting API keys repeatedly across different settings cards, you configure one shared **Provider Connection Pool** and assign specific models to up to five specialized roles.

---

## 1. Unified Provider Pool & Five-Role Routing Hub

Open **Settings → LLM Providers & Model Role Hub**:

1. **Add a Provider Connection:**
   - Supports any **OpenAI-compatible endpoint** (OpenAI, Gemini OpenAI-compatible API, DeepSeek, local **Ollama** at `http://host.docker.internal:11434/v1`, or a local **LiteLLM Proxy** at `http://host.docker.internal:4000/v1`), as well as optional native `litellm` SDK mode (when built with `INSTALL_OPTIONAL=true`).
   - **Keyless Local Endpoints:** Endpoints pointing to `localhost`, `127.0.0.1`, `::1`, or `host.docker.internal` work cleanly with an empty API key.
   - Click **Fetch Models** (`GET {base_url}/models`) to populate the full model dropdown (no artificial truncation), or import models from a LiteLLM YAML file.
2. **Assign Models to the Five Roles:**
   - **Single-Provider Setup (Most Users):** Add just **1** provider (e.g., an API gateway, OpenAI, or Ollama) and pick different models per role from the dropdown.
   - **Mix-and-Match Setup (Power Users):** Add a **2nd** provider (for example, a cloud provider for `Chat` + local Ollama for `Embedding` or `Worker`) and mix them freely across roles.
3. **Per-Role Live Connectivity Probes:**
   - Every role has its own **Test** button with latency reporting: `Chat`, `Worker`, and `Vision` run live completion probes; `Embedding` probes `/embeddings` and displays vector dimensions; `Decision` probes the active Decision protocol (`System One` or `Chat JSON`).

| Role | Required? | Purpose | Fallback Behavior |
| :--- | :---: | :--- | :--- |
| **`Chat`** | Required | Primary conversational persona, tool calls (accounting, schedules, habits, diary, memory), and daily thread continuity. | — |
| **`Worker`** | Optional | Background tasks: proactive reminders, monthly review letters, diary margin feedback, and nightly L4 dreaming consolidation. | Inherits `Chat` if left blank. |
| **`Embedding`** | Optional | L2 semantic vector memory indexing and hybrid search (`POST {base_url}/embeddings`). | Semantic search stays disabled until configured. |
| **`Vision`** | Optional | Multimodal image & scanned PDF reading (receipts, posters, charts, documents). | Inherits `Chat` if left blank. |
| **`Decision`** | Optional | Low-latency pre-turn routing, forget consent safety lock, and unknown-schedule semantic guard. | Completely bypassed (zero overhead, strict Fail-Open) when unassigned. |

<!-- Screenshot: ![Unified Provider Pool and Five-Role Model Routing Hub](../images/model-role-hub.png) -->

---

## 2. L2 Hybrid Semantic Vector Memory

Under **Settings → Semantic Vector Memory** (which reads its endpoint directly from the **`Embedding`** role above):

- **Zero-PyTorch Design:** Calls standard OpenAI-compatible `POST {base_url}/embeddings` over `httpx` (works with cloud models like `text-embedding-3-small` or local Ollama models like `nomic-embed-text`).
- **Dual Vector Engine:** Automatically uses C-accelerated **`sqlite-vec`** when installed (`INSTALL_OPTIONAL=true`), or falls back seamlessly to the built-in **pure-Python cosine engine** with zero startup errors.
- **Hybrid RRF Recall:** Combines SQLite FTS5 keyword matching with cosine vector similarity using Reciprocal Rank Fusion (`k=60`), supports toggleable **Top-K auto-recall**, and enforces SHA-256 forgotten tombstones across search and re-indexing.

---

## 3. Multimodal Image & Batched PDF Reading (Option C Golden Hybrid)

W.A.S.A.T. supports uploading images and PDFs in both **Web Chat** (file picker, drag-and-drop, or `Ctrl+V` clipboard paste) and **Discord `#chat`** (even sending an image/PDF without typing text).

- **Option C Golden Hybrid Vision Bridge:**
  - **Dedicated `Vision` Model + `Chat` Model (Two-Stage):** The `Vision` model (called with `tools=None` for maximum accuracy) extracts structured visual details and classifies the file into 1 of 6 standard categories (`receipt_invoice`, `schedule_poster`, `document_notes`, `screenshot_chat`, `photo_life`, `other`). The structured transcript is then passed to the `Chat` model to run persona replies and tools (such as proposing a Firefly III transaction or adding a schedule).
  - **Same Multimodal Model (Fast Path):** When `Vision` and `Chat` resolve to the same model on a single image, W.A.S.A.T. sends the image directly in one turn—and automatically falls back to two-stage if the upstream API returns HTTP `400` for multimodal + tools.
- **Automatic Large PDF Batch Splitting:**
  - Text-based PDFs are extracted cleanly with `pypdf`; scanned image PDFs have their page images routed through `Vision`.
  - In the browser, **`pdf-lib`** automatically splits oversized PDFs (`> 15 MB` or `> 20 pages`) into safe **10-page chunks** (up to 10 batches per upload), and the backend merges the extracted insights automatically. Production Nginx is pre-configured with `client_max_body_size 20M`.
- **30-Day Storage Governance & `📌` Pin Protection:**
  - Raw files live in `data/attachments/YYYY-MM/` (excluded from Git and Docker builds, never stored as SQLite BLOBs).
  - Unpinned raw files are automatically purged after **30 days** while their `extracted_text` stays searchable forever. Click **`📌`** on any chat attachment—or tell the Agent to pin it—to protect important receipts or documents permanently. Monthly reports also prompt you to review unpinned files from the past month.

<!-- Screenshot: ![Web Chat Multimodal Attachment Tray and Pin Toggle](../images/multimodal-attachment-tray.png) -->

---

## 4. Optional Decision Gate (Dual-Protocol & Fail-Open)

Assigning a lightweight model to the **`Decision`** role unlocks three independent gates under **Settings → Optional Decision Gate**. If no model is assigned, or if an endpoint times out (`4.0s` hard timeout) or fails, every gate **strictly Fails Open** back to W.A.S.A.T.'s native full-tool flow with zero user disruption.

### Supported API Protocols

| Mode | Best For | How It Works |
| :--- | :--- | :--- |
| **`✨ Auto-detect` (Recommended)** | Most setups | Automatically selects `System One` when the model name contains `decision`, `nimble`, or `systemone`; otherwise uses `OpenAI Chat JSON`, with automatic `400`/`404` fallback on probe or call. |
| **`⚡ System One (/v1/systemone)`** | Native System One decision models | Sends parallel `noul` (yes/no probability) and `score` questions to `POST {base_url}/systemone` with **zero output tokens** and sub-second latency. |
| **`💬 OpenAI Chat JSON`** | Any fast chat model (e.g., `gpt-4o-mini`, `qwen2.5`) | Requests a minimal structured JSON classification over standard `/v1/chat/completions`. |

### The Three Gates at a Glance

1. **Gate 1 — Pre-Turn Routing, Conditional Recall & Mood Reading:**
   - Dynamically selects only the relevant subset of W.A.S.A.T.'s **9 tool domains** (cutting **>93%** of tool schema tokens on casual chat and skipping unnecessary Firefly III / Embedding requests).
   - Protected by **5 `<1ms` active-state hard locks** (pending accounting drafts, active forget plans, recent pending notifications, running Pomodoro / previous-turn stickiness, and current-turn attachments) plus always-on `save_user_preference`.
   - Detects user mood/energy (`stressed`, `tired_low`, `neutral`, `playful`) to gently adapt response tone.
2. **Gate 2 — Objective Safe-Forget Consent Lock (`>= 0.90`):**
   - Prevents same-turn forget execution and independently verifies that your follow-up reply is an unambiguous confirmation (`confidence >= 0.90`) before running irreversible memory deletion (without interfering with the Web UI Forget Modal).
3. **Gate 3 — Zero-Blocking Semantic Schedule Guard:**
   - Static L1 away/desk keyword rules always take precedence; only ambiguous active schedule titles are evaluated once per event and cached in memory (`core/schedule_verdict_cache.py`, with a 10-minute cooldown on errors) so the real-time presence engine stays strictly non-blocking.

<!-- Screenshot: ![Optional Decision Gate Protocol Selector and Trace Panel](../images/decision-gate-panel.png) -->
