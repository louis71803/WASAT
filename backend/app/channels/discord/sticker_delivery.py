"""Discord reply sticker delivery (local discord.File <= 8 MB or unfurled online GIF URL)."""

from __future__ import annotations

import importlib
import logging
from io import BytesIO
from pathlib import Path
from typing import Any

from app.channels.discord.notify_dispatch import MAX_DISCORD_UPLOAD_BYTES
from app.channels.discord.reactions import record_bot_message

logger = logging.getLogger("channels.discord.stickers")


async def send_reply_sticker_to_channel(
    channel: Any,
    sticker: dict[str, Any] | None,
    *,
    assistant_msg_id: int | None = None,
    persona_id: int | None = None,
) -> bool:
    """Deliver a reply sticker to Discord and register its message ID for EMA emoji feedback."""
    if not sticker or not isinstance(sticker, dict):
        return False
    source = str(sticker.get("source") or "").strip()
    title = str(sticker.get("title") or "sticker").strip()
    url = str(sticker.get("url") or "").strip()

    try:
        sent: Any = None
        if source == "online_gif":
            if not url.startswith(("http://", "https://")):
                return False
            sent = await channel.send(url)
        else:
            raw_local = str(sticker.get("local_path") or "").strip()
            if not raw_local:
                return False
            abs_path = Path(raw_local)
            if not abs_path.exists() or not abs_path.is_file():
                return False
            if abs_path.stat().st_size > MAX_DISCORD_UPLOAD_BYTES:
                logger.warning("Skipped Discord sticker %s: exceeds 8 MB limit.", abs_path.name)
                return False
            try:
                discord = importlib.import_module("discord")
            except ImportError:
                logger.warning("discord.py unavailable; skipping sticker file delivery.")
                return False
            sent = await channel.send(
                file=discord.File(BytesIO(abs_path.read_bytes()), filename=abs_path.name)
            )

        sent_id = getattr(sent, "id", None) if sent is not None else None
        if sent_id is not None:
            record_bot_message(
                sent_id,
                assistant_msg_id,
                f"[sticker:{title}]",
                persona_id=persona_id,
                is_sticker=True,
            )
        return True
    except Exception as exc:  # noqa: BLE001 — isolate Discord sticker send failures
        logger.warning("Failed sending reply sticker to Discord: %s", exc)
        return False
