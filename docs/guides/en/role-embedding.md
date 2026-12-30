# 🧠 Embedding — Helping Your Companion Remember Long-Term

Normal search only finds exact words. **Semantic memory** lets your companion recall past moments by **meaning**—so even if you wrote "went to the dentist" weeks ago and ask "what was that clinic called?" today, your companion still remembers.

## How Does Auto-Recall Work?

- Once enabled, past chats and diary entries are quietly indexed by meaning in the background.
- With **Auto-Recall** turned on, your companion automatically pulls the most relevant past snippets during conversation so replies feel naturally connected over time.
- If you also configure **Decision**, casual small talk skips unnecessary lookups automatically.

## Recommended Model

- Pick a dedicated **Embedding model** (regular chat models will not work in this slot).
- Either an inexpensive cloud embedding model or a free local Ollama embedding model works well. Click **Test** on the right—seeing a dimension number confirms it is ready.

## When Should You Click Backfill vs. Rebuild?

- **Day to day**: You do not need to touch these buttons; new chats and diary entries are indexed automatically.
- **Backfill**: Click once when first enabling semantic memory to index older chats and diary entries.
- **Rebuild**: Only needed if you **switch to a different embedding model** or see a mismatch notice.
- **Cost tip**: Embedding models are typically the cheapest models available, costing only pennies for months of personal history.
