"""Zero-dependency host presence heartbeat agent for W.A.S.A.T.

Privacy guarantee (NOT a keylogger):
- Reads ONLY OS idle seconds since last keyboard/mouse input (`idle_sec`)
  and whether a fullscreen app/game/presentation is active (`is_fullscreen`).
- NEVER reads keystrokes, mouse coordinates, window titles, or screenshots.
- Uses strictly Python 3.11+ standard library so Windows users can run it
  directly with `python tools/presence_agent.py` or `pythonw tools/presence_agent.py`.
"""

from __future__ import annotations

import argparse
import ctypes
import json
import platform
import re
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Protocol

_MACOS_HID_IDLE_RE = re.compile(r'"HIDIdleTime"\s*=\s*(\d+)')
_QUNS_FULLSCREEN_STATES = frozenset({2, 3, 4})  # QUNS_BUSY, D3D_FULL_SCREEN, PRESENTATION_MODE


@dataclass(frozen=True, slots=True)
class PresenceSample:
    """Single non-intrusive OS presence reading."""

    idle_sec: int
    is_fullscreen: bool
    os_type: str


class PresenceProvider(Protocol):
    """Cross-platform host idle & fullscreen provider interface."""

    def sample(self) -> PresenceSample: ...


def parse_macos_ioreg_idle(stdout: str) -> int | None:
    """Parse HIDIdleTime (nanoseconds) from `ioreg -c IOHIDSystem` output into whole seconds."""
    if not stdout:
        return None
    match = _MACOS_HID_IDLE_RE.search(stdout)
    if not match:
        return None
    try:
        nanos = int(match.group(1))
    except ValueError:
        return None
    return max(0, nanos // 1_000_000_000)


def parse_xprintidle_output(stdout: str) -> int | None:
    """Parse millisecond output from Linux `xprintidle` into whole seconds."""
    cleaned = (stdout or "").strip()
    if not cleaned:
        return None
    first_token = cleaned.splitlines()[0].strip()
    try:
        millis = int(first_token)
    except ValueError:
        return None
    return max(0, millis // 1000)


def build_heartbeat_payload(
    *,
    device_id: str,
    os_type: str,
    idle_sec: int,
    is_fullscreen: bool,
) -> dict[str, object]:
    """Assemble POST /api/v1/presence/heartbeat JSON body."""
    return {
        "device_id": device_id.strip() or "unknown-host",
        "os_type": os_type.strip().lower() or "unknown",
        "idle_sec": max(0, int(idle_sec)),
        "is_fullscreen": bool(is_fullscreen),
        "source": "host_agent",
    }


class _WinLastInputInfo(ctypes.Structure):
    _fields_ = [("cbSize", ctypes.c_uint), ("dwTime", ctypes.c_uint)]


class WindowsPresenceProvider:
    """Tier-1 Windows provider using Win32 GetLastInputInfo & SHQueryUserNotificationState."""

    def _read_idle_sec(self) -> int:
        user32 = getattr(ctypes, "windll", None)
        if user32 is None:
            return 0
        info = _WinLastInputInfo()
        info.cbSize = ctypes.sizeof(_WinLastInputInfo)
        if not ctypes.windll.user32.GetLastInputInfo(ctypes.byref(info)):
            return 0
        get_tick64 = getattr(ctypes.windll.kernel32, "GetTickCount64", None)
        if get_tick64 is not None:
            get_tick64.restype = ctypes.c_ulonglong
            now_tick_32 = int(get_tick64()) & 0xFFFFFFFF
        else:
            now_tick_32 = int(ctypes.windll.kernel32.GetTickCount()) & 0xFFFFFFFF
        elapsed_ms = (now_tick_32 - int(info.dwTime)) & 0xFFFFFFFF
        return max(0, elapsed_ms // 1000)

    def _read_is_fullscreen(self) -> bool:
        try:
            state = ctypes.c_int(0)
            hr = ctypes.windll.shell32.SHQueryUserNotificationState(ctypes.byref(state))
            return hr == 0 and int(state.value) in _QUNS_FULLSCREEN_STATES
        except (AttributeError, OSError):
            return False

    def sample(self) -> PresenceSample:
        return PresenceSample(
            idle_sec=self._read_idle_sec(),
            is_fullscreen=self._read_is_fullscreen(),
            os_type="windows",
        )


class MacOSPresenceProvider:
    """Best-effort macOS provider parsing `ioreg -c IOHIDSystem`."""

    def sample(self) -> PresenceSample:
        idle_sec = 0
        try:
            proc = subprocess.run(
                ["ioreg", "-c", "IOHIDSystem"],
                capture_output=True,
                text=True,
                timeout=3,
                check=False,
            )
            parsed = parse_macos_ioreg_idle(proc.stdout)
            if parsed is not None:
                idle_sec = parsed
        except (OSError, subprocess.SubprocessError):
            pass
        return PresenceSample(idle_sec=idle_sec, is_fullscreen=False, os_type="macos")


class _XScreenSaverInfo(ctypes.Structure):
    _fields_ = [
        ("window", ctypes.c_ulong),
        ("state", ctypes.c_int),
        ("kind", ctypes.c_int),
        ("til_or_since", ctypes.c_ulong),
        ("idle", ctypes.c_ulong),
        ("event_mask", ctypes.c_ulong),
    ]


class LinuxPresenceProvider:
    """Best-effort Linux X11 provider trying `xprintidle`, then `libXss.so.1`, else graceful fallback."""

    def _try_xprintidle(self) -> int | None:
        try:
            proc = subprocess.run(
                ["xprintidle"],
                capture_output=True,
                text=True,
                timeout=2,
                check=False,
            )
            if proc.returncode == 0:
                return parse_xprintidle_output(proc.stdout)
        except (OSError, subprocess.SubprocessError):
            pass
        return None

    def _try_libxss(self) -> int | None:
        try:
            xlib = ctypes.CDLL("libX11.so.6")
            xss = ctypes.CDLL("libXss.so.1")
            xlib.XOpenDisplay.restype = ctypes.c_void_p
            display = xlib.XOpenDisplay(None)
            if not display:
                return None
            try:
                xss.XScreenSaverAllocInfo.restype = ctypes.POINTER(_XScreenSaverInfo)
                info = xss.XScreenSaverAllocInfo()
                if not info:
                    return None
                try:
                    root = xlib.XDefaultRootWindow(ctypes.c_void_p(display))
                    if xss.XScreenSaverQueryInfo(ctypes.c_void_p(display), root, info):
                        return max(0, int(info.contents.idle) // 1000)
                finally:
                    xlib.XFree(info)
            finally:
                xlib.XCloseDisplay(ctypes.c_void_p(display))
        except (OSError, AttributeError):
            pass
        return None

    def sample(self) -> PresenceSample:
        idle_sec = self._try_xprintidle()
        if idle_sec is None:
            idle_sec = self._try_libxss()
        return PresenceSample(idle_sec=idle_sec or 0, is_fullscreen=False, os_type="linux")


class FallbackPresenceProvider:
    """Safe no-op fallback for unsupported platforms."""

    def __init__(self, os_name: str) -> None:
        self._os_name = os_name.lower() or "unknown"

    def sample(self) -> PresenceSample:
        return PresenceSample(idle_sec=0, is_fullscreen=False, os_type=self._os_name)


def select_provider(system_name: str | None = None) -> PresenceProvider:
    """Choose the appropriate OS presence provider."""
    sys_name = (system_name or platform.system()).strip().lower()
    if sys_name == "windows":
        return WindowsPresenceProvider()
    if sys_name == "darwin":
        return MacOSPresenceProvider()
    if sys_name == "linux":
        return LinuxPresenceProvider()
    return FallbackPresenceProvider(sys_name)


def send_heartbeat(base_url: str, payload: dict[str, object], timeout_sec: float = 5.0) -> bool:
    """POST heartbeat JSON to W.A.S.A.T. backend; return True on 2xx, False on transient error."""
    endpoint = base_url.rstrip("/") + "/api/v1/presence/heartbeat"
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        endpoint,
        data=body,
        headers={"Content-Type": "application/json", "Accept": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout_sec) as resp:
            return 200 <= int(getattr(resp, "status", 200)) < 300
    except (urllib.error.URLError, OSError, TimeoutError):
        return False


def main(argv: list[str] | None = None) -> int:
    """CLI entry point for continuous or single-shot host presence reporting."""
    parser = argparse.ArgumentParser(description="W.A.S.A.T. zero-dependency host presence agent")
    parser.add_argument("--url", default="http://localhost:3000", help="W.A.S.A.T. base URL")
    parser.add_argument("--interval", type=int, default=15, help="Heartbeat interval in seconds")
    parser.add_argument("--device-id", default=socket.gethostname(), help="Device identifier")
    parser.add_argument("--once", action="store_true", help="Send a single heartbeat and exit")
    args = parser.parse_args(argv)

    provider = select_provider()
    interval = max(5, int(args.interval))

    while True:
        sample = provider.sample()
        payload = build_heartbeat_payload(
            device_id=args.device_id,
            os_type=sample.os_type,
            idle_sec=sample.idle_sec,
            is_fullscreen=sample.is_fullscreen,
        )
        ok = send_heartbeat(args.url, payload)
        if args.once:
            return 0 if ok else 1
        try:
            time.sleep(interval)
        except KeyboardInterrupt:
            return 0


if __name__ == "__main__":
    sys.exit(main())
