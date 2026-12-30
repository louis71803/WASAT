[English](../en/firefly-setup.md) | [繁體中文](../zh-TW/firefly-setup.md) · [← Back to README](../../../README.md)

# Firefly III Integration Guide

W.A.S.A.T. integrates with [Firefly III](https://github.com/firefly-iii/firefly-iii) strictly as a **zero-intrusion external service** over its official REST API v1 (`Authorization: Bearer <PAT>`). W.A.S.A.T. never modifies Firefly III source code and never connects directly to Firefly's MariaDB/PostgreSQL database.

---

## 1. Choose Your Deployment Path

Pick the option that matches your environment:

| Deployment Path | Best For | Firefly URL for W.A.S.A.T. |
| :--- | :--- | :--- |
| **A. Connect to Existing Firefly III** | Users already running Firefly III on the same host or LAN | Docker backend: `http://host.docker.internal:<your-firefly-port>`<br>Local Python backend: `http://localhost:<your-firefly-port>` |
| **B. All-in-One Docker Stack (`--profile with-firefly`)** | Fresh self-hosted installs without an existing ledger | Docker backend: `http://firefly-core:8080`<br>Browser UI: `http://localhost:8080` |
| **C. Isolated Dev Sandbox (`docker-compose.dev.yml`)** | Contributors testing AI accounting without risking a real ledger | Local Python backend: `http://localhost:18080`<br>Browser UI: `http://localhost:18080` |

### Option A: Connect to an Existing Firefly III Instance (Default)

`infra/docker-compose.yml` enables `host.docker.internal:host-gateway` out of the box so the W.A.S.A.T. backend container can reach a Firefly III container already running on your host machine without merging compose files:

1. In `.env`, set:
   ```env
   FIREFLY_BASE_URL=http://host.docker.internal:<your-firefly-port>
   FIREFLY_API_TOKEN=<your-firefly-pat>
   ```
   *(If running the backend directly via local Python/Conda instead of Docker, use `http://localhost:<your-firefly-port>`.)*
2. Start W.A.S.A.T. without spawning a duplicate Firefly container:
   ```bash
   docker compose -f infra/docker-compose.yml up -d
   ```

### Option B: All-in-One Fresh Setup (`--profile with-firefly`)

If you do not have Firefly III yet, start W.A.S.A.T. together with a dedicated MariaDB + Firefly III stack:

1. In `.env`, point W.A.S.A.T. to the internal Firefly service name:
   ```env
   FIREFLY_BASE_URL=http://firefly-core:8080
   ```
2. Launch all services:
   ```bash
   docker compose -f infra/docker-compose.yml --profile with-firefly up -d
   ```
3. Open `http://localhost:8080`, register your initial Firefly III user, and create at least one Asset Account and Currency.

### Option C: Isolated Development Sandbox (Port `18080`)

When developing or testing new prompts/tools, **never point dev tests at a real ledger**. Launch the isolated sandbox on port `18080` with its own volume (`wasat_dev_firefly_db`):

```bash
docker compose -f infra/docker-compose.dev.yml up -d
```

- Access the sandbox UI at `http://localhost:18080`.
- Keep `FIREFLY_BASE_URL=http://localhost:18080` in `.env` during development.
- Reset the sandbox anytime with `docker compose -f infra/docker-compose.dev.yml down -v`.

---

## 2. Create a Personal Access Token (PAT)

1. Sign in to your Firefly III web interface.
2. In the left sidebar, go to **Options → Profile → OAuth**.
3. Under **Personal Access Tokens**, click **Create New Token**.
4. Give it a recognizable name (for example, `WASAT`), click **Create**, and copy the generated token immediately.

![Firefly III Personal Access Token](../images/firefly-pat.png)

5. Configure the token in W.A.S.A.T. using **either** method:
   - **Web UI (Recommended):** Open W.A.S.A.T. → **Settings → Appearance & External Integrations → Firefly III Connection**, enter the Base URL and Personal Access Token (encrypted with Fernet in SQLite and always masked on reload), then click **Test Connection**.
   - **`.env` File:** Set `FIREFLY_BASE_URL` and `FIREFLY_API_TOKEN`, then restart the backend (`docker compose -f infra/docker-compose.yml restart wasat-backend`).

> **Graceful Degradation:** If Firefly III is offline or the PAT is not yet configured, W.A.S.A.T. still boots normally—chat, scheduling, habits, diary, and monthly reports remain available.

---

## 3. Multi-Currency Isolation & HITL Safety Boundaries

W.A.S.A.T. is designed around strict accounting accuracy and user control:

- **Strict Multi-Currency Isolation:** Summaries, the monthly finance overview (supporting daily line chart, cumulative budget curve, and horizontal category bar chart views), `/summary` Discord embeds, and monthly reports group transactions strictly by currency code (e.g., `TWD`, `USD`, `EUR`). Totals are **never** blindly added across currencies.
- **Native Account Currency Inheritance & Suffix Normalization:** When proposing a transaction, if you omit the currency, W.A.S.A.T. automatically inherits the selected asset account's native currency. If an LLM appends a currency suffix to an account name (e.g., `Cash Wallet (TWD)`), the backend automatically normalizes it to match your real Firefly account.
- **Human-in-the-Loop (HITL) Two-Step Confirmation & Post-Entry Editing:**
  1. When you mention spending, income, or a transfer in Web Chat or Discord (or upload a receipt photo), the Agent calls `propose_transaction` to create an editable **pending draft card** (supporting withdrawals, deposits, transfers, categories, and tags).
  2. Nothing is written to Firefly III until you review or edit the fields and click **Confirm** (either on the Web draft card or on the Discord `#notify` confirmation card).
  3. **Edit Already-Posted Transactions:** Need to add a tag or adjust a category/description after posting? Ask the Agent in chat (`list_recent_transactions` / `update_transaction`) or call `PATCH /api/v1/finance/transactions/{tx_id}` to safely merge updates without duplicating entries.
  4. **Click to Edit or Delete Entries:** Click any item in the Dashboard's recent transactions list to edit its details (description, amount, category, account, tags, etc.) or delete the mistaken entry directly in the popup modal (`DELETE /api/v1/transactions/{id}`).

<!-- 📸 TODO Screenshot: ![W.A.S.A.T. HITL Accounting Draft Card](../images/firefly-hitl-card.png) -->

- **Hard 80/20 Security Boundary — Zero AI Account Creation:** The AI Agent is strictly prohibited from creating Firefly III asset accounts, budgets, or currencies automatically. Perform structural ledger setup in Firefly III's native web interface (accessible via the shortcut link on the W.A.S.A.T. Dashboard), and let W.A.S.A.T. handle fast daily logging and insights.
