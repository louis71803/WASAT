[English](../en/ai-models-setup.md) | [繁體中文](../zh-TW/ai-models-setup.md) · [← Back to README](../../../README.md)

# AI Models, Five-Role Routing Hub, Multimodal & Optional Decision Gate Guide

W.A.S.A.T. separates **AI provider connections** from **functional model roles**. Configure one shared **Provider Connection Pool**, then assign models across five streamlined single-line role rows—each with a right-aligned **`📖`** plain-language guide icon and a live **`Test`** button.

---

## 1. Unified Provider Pool & Five-Role Routing Hub

Open **Settings → AI Provider Connections**:

1. **Manage Provider Connections (`Provider Connections & API Keys` accordion):**
   - Supports any **OpenAI-compatible endpoint** (OpenAI, Gemini OpenAI-compatible API, DeepSeek, local **Ollama** at `http://host.docker.internal:11434/v1`, or a local **LiteLLM Proxy** at `http://host.docker.internal:4000/v1`), as well as optional native `litellm` SDK mode (`INSTALL_OPTIONAL=true`).
   - **Keyless Local Endpoints:** Endpoints pointing to `localhost`, `127.0.0.1`, `::1`, or `host.docker.internal` work cleanly with an empty API key.
   - Click **Fetch Models** (`GET {base_url}/models`) to populate the full model list without truncation, or import a LiteLLM YAML file.

<!-- 📸 TODO Screenshot: ![AI Provider Connection Pool Accordion](../images/guide-ai-provider-pool.png) -->

2. **Assign Models Across the 5 Streamlined Role Rows:**
   - **Single-Provider Setup (Most Users):** Add just **1** provider and pick different models per role from the dropdown.
   - **Mix-and-Match Setup (Power Users):** Add a **2nd** provider (e.g., cloud `Chat` + local Ollama `Embedding`/`Worker`) and route each role independently.
   - Click any role row to expand its dedicated sub-panel (Proactive & Presence under `Chat`, Memory Maintenance under `Worker`, Semantic Index under `Embedding`, Multimodal under `Vision`, and Decision Gates under `Decision`).
   - On the right side of every row, click **`📖`** to open that role's plain-language manual (`role-*.md`) or **`Test`** for a live latency probe.

| Role | Required? | Plain-Language Guide | Purpose & Fallback |
| :--- | :---: | :--- | :--- |
| **`Chat`** | Required | [role-chat.md](role-chat.md) | Primary persona conversation, tools, and merged Proactive + 20-20-20 Presence controls. |
| **`Worker`** | Optional | [role-worker.md](role-worker.md) | Background proactive messages, monthly letters, diary margin feedback, and L4 dreaming. Inherits `Chat` if blank. |
| **`Embedding`** | Optional | [role-embedding.md](role-embedding.md) | L2 hybrid vector memory (`POST {base_url}/embeddings`, `sqlite-vec` or built-in pure-Python cosine). Stays off until configured. |
| **`Vision`** | Optional | [role-vision.md](role-vision.md) | Multimodal image, sticker, GIF, and scanned PDF reading. Inherits `Chat` if blank. |
| **`Decision`** | Optional | [role-decision.md](role-decision.md) | Low-latency Gates 1–4 (10-domain tool routing, forget lock, desk schedule guard, 2.5D avatar expression director). Bypassed with strict Fail-Open when unassigned. |

<!-- 📸 TODO Screenshot: ![Five-Role Model Routing Hub with Right-Aligned Guide and Test Buttons](../images/guide-ai-role-hub.png) -->

---

## 2. L2 Hybrid Semantic Vector Memory

Expand the **`Embedding`** role row under **Settings → AI Provider Connections**:

- **Zero-PyTorch Design:** Calls standard OpenAI-compatible `POST {base_url}/embeddings` over `httpx` (works with cloud models like `text-embedding-3-small` or local Ollama models like `nomic-embed-text`).
- **Dual Vector Engine:** Automatically uses C-accelerated **`sqlite-vec`** when installed (`INSTALL_OPTIONAL=true`), or falls back seamlessly to the built-in **pure-Python cosine engine** with zero startup errors.
- **Linked Auto-Recall & Gentle Time Decay:** Enabling semantic memory links Top-K impression-style auto-recall by default with gentle recency weighting (`>= 0.78`), RRF (`k=60`) hybrid fusion, and SHA-256 forgotten tombstone enforcement.

---

## 3. Multimodal Images, 10-File Mixed Uploads & Batched PDF Reading

W.A.S.A.T. supports uploading up to **10 mixed image/PDF files per turn** in **Web Chat** (file picker, drag-and-drop, or `Ctrl+V` paste) and **Discord `#chat`** (including native stickers, built-in GIFs, and caption-free image drops). Partners can also send stored attachments or stickers back in chat.

- **Option C Golden Hybrid Vision Bridge:**
  - **Dedicated `Vision` + `Chat` (Two-Stage):** `Vision` (`tools=None`) extracts structured text and assigns 1 of 7 standard categories (`receipt_invoice`, `schedule_poster`, `document_notes`, `screenshot_chat`, `photo_life`, `meme_sticker`, `other`), then passes the clean summary to `Chat` for persona replies and tool execution.
  - **Same Multimodal Model (Fast Path):** Sends single images directly in one turn with automatic HTTP `400` fallback to two-stage.
- **Automatic Large PDF Batch Splitting:**
  - Text PDFs are extracted via `pypdf`; scanned PDFs route page images to `Vision`; animated GIF/APNG/WebP files extract a non-blank representative frame automatically.
  - In the browser, **`pdf-lib`** splits large PDFs (`> 15 MB` or `> 20 pages`) into **10-page batches** (up to 10 batches), merged cleanly by the backend. Production Nginx allows `client_max_body_size 20M`.
- **30-Day Governance & `📌` Pin Protection:**
  - Raw files live in `data/attachments/YYYY-MM/` (excluded from Git/Docker). Unpinned files auto-purge after **30 days** while keeping searchable `extracted_text` forever; click **`📌`** (or ask the Agent) to pin important items permanently.

---

## 4. Optional Decision Gate (Gates 1–4, Dual-Protocol & Fail-Open)

Expand the **`Decision`** role row under **Settings → AI Provider Connections**. When unassigned—or on any `4.0s` timeout/error—every gate **strictly Fails Open** back to the native full-tool flow.

### Supported API Protocols

| Mode | Best For | How It Works |
| :--- | :--- | :--- |
| **`✨ Auto-detect` (Recommended)** | Most setups | Automatically picks `System One` if the model name contains `decision`, `nimble`, or `systemone`; otherwise uses `OpenAI Chat JSON`, with automatic `400`/`404` fallback. |
| **`⚡ System One (/v1/systemone)`** | Native System One decision models | Sends parallel `noul` and `score` questions to `POST {base_url}/systemone` with **zero output tokens** and sub-second latency. |
| **`💬 OpenAI Chat JSON`** | Fast chat models (e.g., `gpt-4o-mini`, `qwen2.5`) | Uses standard `/v1/chat/completions` with minimal structured JSON output. |

### Gates 1–4 at a Glance

1. **Gate 1 — 10-Domain Tool Routing, Conditional Recall & Mood Reading:** Dynamically prunes W.A.S.A.T.'s **10 tool domains** (including `web_search` and `send_sticker`, saving **>93%** tool tokens on casual chat) while enforcing active-state hard locks (`<1ms`) and always-on `save_user_preference`.
2. **Gate 2 — Objective Safe-Forget Consent Lock (`>= 0.90`):** Blocks same-turn forget execution and independently confirms unambiguous user consent before irreversible deletion.
3. **Gate 3 — Zero-Blocking Semantic Desk-Schedule Cache:** Evaluates ambiguous active calendar titles once per event into an O(1) memory cache (with 10-minute error cooldown) while always prioritizing L1 away/desk keyword rules.
4. **Gate 4 — 2.5D Avatar Expression Director & Emotional Afterglow:** Drives subtle `zeikar/iki` facial expressions, loop cues, and emotional carry-over across turns.

<!-- 📸 TODO Screenshot: ![Optional Decision Gate Protocol Selector and Trace Panel](../images/guide-decision-gates.png) -->
