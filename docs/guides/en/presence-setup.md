[English](../en/presence-setup.md) | [繁體中文](../zh-TW/presence-setup.md) · [← Back to README](../../../README.md)

# Host Presence Agent & 20-20-20 Micro-Break Guide

W.A.S.A.T. includes an optional, zero-dependency host presence agent (`tools/presence_agent.py`) paired with an evidence-based **20-20-20 eye-care & hourly stretch wellness engine** inspired by [Stretchly](https://github.com/hovancik/stretchly). When a break triggers, your Virtual HoloCubic (and future physical hardware) switches into the **`BREAK_COMPANION`** countdown view.

---

## 1. Transparent Privacy Statement (NOT a Keylogger)

`tools/presence_agent.py` is written in **100% Python 3.11+ standard library** (under 300 lines, easy to audit directly in `tools/presence_agent.py`) with strict privacy boundaries:

- **What it reads:** ONLY two OS-level values:
  1. `idle_sec` — whole seconds elapsed since the last keyboard or mouse activity.
  2. `is_fullscreen` — boolean indicating whether a fullscreen application, game, or presentation is active.
- **What it NEVER reads:** Zero keystrokes, zero mouse coordinates, zero window titles, zero process lists, and zero screenshots.
- **Where data goes:** Sent exclusively via local HTTP POST to your own machine (`http://127.0.0.1:3000/api/v1/presence/heartbeat` by default, or `localhost`). Heartbeats live strictly **in memory** inside `PresenceTracker` (with separate host & browser slots) and are never written to SQLite every 15 seconds.

---

## 2. Enable in W.A.S.A.T. Settings

1. Open W.A.S.A.T. → **Settings → AI Provider Connections → `Chat` (Primary Conversation) → Merged Proactive Companion & Presence Wellness Panel**.
2. Check **Enable Micro-Break & Sedentary Wellness Engine**.
3. Check **Enable Host Presence Detection** (if you plan to run `tools/presence_agent.py`).
4. Click **Save Settings**. You can also click **Preview Micro-Break** or **Preview Long Break** anytime to test the `BREAK_COMPANION` display (and Web toast) immediately.

<!-- 📸 TODO Screenshot: ![Merged Proactive Companion and 20-20-20 Presence Wellness Panel](../images/guide-presence-merged-panel.png) -->

---

## 3. Running `tools/presence_agent.py` by Platform

### CLI Arguments

| Flag | Default | Description |
| :--- | :--- | :--- |
| `--url` | `http://127.0.0.1:3000` | Base URL of your local W.A.S.A.T. instance (defaults to IPv4 loopback to avoid Windows `localhost` IPv6 delays; use `http://127.0.0.1:8000` when running local dev backend directly). |
| `--interval` | `15` | Heartbeat interval in seconds (minimum `5`). |
| `--device-id` | Local hostname | Friendly device identifier shown in presence status. |
| `--once` | `false` | Send a single heartbeat and exit (`0` on success, `1` on connection error). |

### Windows (Tier-1 Tested Support)

Uses native Win32 `user32.GetLastInputInfo()` and `shell32.SHQueryUserNotificationState()` via `ctypes`—no `pip install` required.

- **Easiest One-Click Launch:** Double-clicking **`start-wasat.bat`** at the repository root automatically starts Docker Compose **and** launches `tools/presence_agent.py` silently in the background via `pythonw` (`stop-wasat.bat` stops both cleanly).
- **One-Click Login Auto-Start Helper:** Run **`tools/setup-presence-autostart.bat`** to register (or remove) the Windows Startup shortcut automatically without manual shortcut creation.

1. **One-shot connectivity check** (from the `WASAT` repository root):
   ```powershell
   python tools/presence_agent.py --once
   echo $LASTEXITCODE
   ```
   *(Prints `[OK] Heartbeat accepted -> ...` and exits `0` on success; check the merged panel to confirm the green `Host Presence (Windows)` badge.)*

2. **Silent background run (no black console window, `pythonw`-safe):**
   ```powershell
   pythonw tools/presence_agent.py
   ```
   *(For local dev mode without Docker, append `--url http://127.0.0.1:8000`.)*

3. **Manual auto-start via `shell:startup` (alternative to `setup-presence-autostart.bat`):**
   - Press `Win + R`, type `shell:startup`, and press Enter.
   - Right-click inside the Startup folder → **New → Shortcut**.
   - Set **Target** to:
     ```text
     pythonw.exe "<path-to-WASAT>/tools/presence_agent.py" --url http://127.0.0.1:3000
     ```
     *(Replace `<path-to-WASAT>` with your actual local clone directory, or point directly to your Python environment's `pythonw.exe`.)*
   - Name the shortcut `WASAT Presence Agent` and click **Finish**.

### macOS & Linux (Community Best-Effort + Browser Fallback)

- **macOS:** Reads `HIDIdleTime` via `ioreg -c IOHIDSystem` (`is_fullscreen` defaults to `false`). Run `python3 tools/presence_agent.py` (or register as a `launchd` user agent).
- **Linux (X11):** Tries `xprintidle` first, then `libXss.so.1` via `ctypes` (`is_fullscreen` defaults to `false`). On Wayland or headless setups where neither is available, it degrades gracefully without crashing.
- **Automatic Browser Fallback (Dual-Slot Priority):** Even if you never run `tools/presence_agent.py`, keeping the W.A.S.A.T. web tab open automatically sends lightweight `source: "browser"` activity heartbeats so the break engine still works out of the box. When the host agent is running, its heartbeat slot holds strict 60-second priority so browser tabs never overwrite accurate OS-level presence.

---

## 4. Evidence-Based Break Rhythm & Health-First Pause Switches

| Setting | Default | Behavior |
| :--- | :--- | :--- |
| **Micro-Break (20-20-20 Eye Rule)** | Every `20` min for `20` sec | Guided eye relaxation (look 6 m / 20 ft away) & hydration prompts (zero LLM cost). |
| **Long Break (Hourly Stretch)** | Every `60` min for `5` min (`300` sec) | Stand up, stretch shoulders/neck, and move away from the desk. |
| **Idle Pause Threshold** | `120` sec (`2` min) | Pauses sedentary accumulation when you step away briefly. |
| **Idle Reset Threshold** | `300` sec (`5` min) | Resets your continuous active timer to `0` after a real natural break (or `>60s` without heartbeat). |
| **Snooze Duration** | `5` min | Postpones the current break when you need a few more minutes to wrap up. |

### Health-First Optional Pause Switches

- **Pause during Fullscreen (`break_pause_during_fullscreen`) — Default: `OFF` (`false`)**
  Health comes first by default, so long gaming or video sessions won't silently skip eye breaks. Enable this switch if you prefer strict Do Not Disturb during fullscreen presentations or movies.
- **Pause during Pomodoro (`break_pause_during_pomodoro`) — Default: `OFF` (`false`)**
  Protects eyes and hydration during extended focus cycles. Enable if you want strictly uninterrupted Pomodoro sprints.
- **Pause during Away Schedules (`break_pause_during_away_schedule`) — Default: `ON` (`true`)**
  Integrates with your Timeline / Google Calendar schedule guard (and optional Decision Gate 3 O(1) semantic schedule cache) so outdoor or away events automatically silence desk break prompts.
- **Desk-Only Proactive Reminder Integration:**
  Proactive companion rules marked as **Desk Only** (such as hydration check-ins) read your live host presence state so reminders stay silent when you are away from the computer; triggered breaks can also bridge into persona chat messages inside your shared daily thread.

### HoloCubic / VirtualCubic `BREAK_COMPANION` Controls

When a break starts, the 68×46 mm display transitions to **`BREAK_COMPANION`** with a live progress bar and animated companion cue (`drink_water`, `look_far`, `stretch`, or `breathe`):

- **`HOME` (short press):** Mark break **Done** (`done`) and return to `IDLE`.
- **`RIGHT` (short press):** **Snooze** for `5` minutes (`snooze`).
- **`LEFT` (short press):** **Skip** this break (`skip`).

<!-- 📸 TODO Screenshot: ![Virtual HoloCubic BREAK_COMPANION View](../images/presence-cubic-break.png) -->

All break completions and skips are recorded in the standalone **Notification Center** (`source_type='break'`) and summarized in your 30-day compliance stats and nightly L4 dreaming reflections.
