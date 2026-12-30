"""Async Discord Bot lifecycle manager (FastAPI Event Loop, Slash Commands, EventBus proactive push)."""

import asyncio
import importlib
import importlib.util
import logging
from typing import Any

import aiosqlite

from app.channels.discord.commands import register_slash_commands
from app.channels.discord.config import (
    get_discord_runtime_config,
    get_masked_discord_config,
    parse_allowed_user_ids,
)
from app.channels.discord.debounce import (
    BufferedDiscordMessage,
    DiscordMessageDebouncer,
    MergedDiscordBurst,
)
from app.channels.discord.message_handler import (
    handle_discord_message,
    handle_discord_raw_reaction_add,
    should_accept_discord_message,
    split_message_content,
)
from app.channels.discord.notify_dispatch import dispatch_proactive_to_discord
from app.channels.discord.schemas import DiscordStatusResponse, TestNotifyResponse
from app.core.database import get_db_connection
from app.core.events import ProactiveMessageEvent, event_bus

logger = logging.getLogger("channels.discord")

__all__ = ["DiscordBotManager", "discord_bot_manager", "is_discord_installed", "split_message_content"]


def is_discord_installed() -> bool:
    """Check if discord.py is installed in the current environment without importing it."""
    return importlib.util.find_spec("discord") is not None


class DiscordBotManager:
    """Manages the background discord.Client life-cycle within FastAPI's async event loop."""

    def __init__(self) -> None:
        self._client: Any = None
        self._tree: Any = None
        self._task: asyncio.Task[None] | None = None
        self._last_error: str | None = None
        self._event_bus_bound: bool = False
        self._debouncer: DiscordMessageDebouncer | None = None

    @property
    def is_running(self) -> bool:
        return bool(self._client and self._client.is_ready() and self._task and not self._task.done())

    def bind_event_bus(self) -> None:
        """Subscribe to ProactiveMessageEvent on the central EventBus."""
        event_bus.subscribe(ProactiveMessageEvent, self.on_proactive_message)
        self._event_bus_bound = True

    async def get_status(self, db: aiosqlite.Connection) -> DiscordStatusResponse:
        """Query current runtime status, guild counts, and masked configuration."""
        installed = is_discord_installed()
        masked_cfg = await get_masked_discord_config(db)
        bot_user_str = str(self._client.user) if self._client and self._client.user else None
        guild_cnt = len(self._client.guilds) if self._client and getattr(self._client, "guilds", None) else 0

        return DiscordStatusResponse(
            installed=installed,
            enabled=masked_cfg.enabled,
            running=self.is_running,
            bot_user=bot_user_str,
            guild_count=guild_cnt,
            last_error=self._last_error,
            config=masked_cfg,
        )

    def _build_client(self) -> tuple[Any, Any]:
        """Instantiate discord.Client and CommandTree with required intents."""
        discord = importlib.import_module("discord")
        intents = discord.Intents.default()
        intents.message_content = True
        intents.dm_messages = True
        intents.guild_messages = True
        intents.reactions = True

        client = discord.Client(intents=intents)
        tree = discord.app_commands.CommandTree(client)

        @client.event
        async def on_ready() -> None:
            logger.info("Discord bot logged in as %s (%s)", client.user, client.user.id if client.user else "")
            self._last_error = None
            try:
                await tree.sync()
                for g in client.guilds:
                    tree.copy_global_to(guild=g)
                    await tree.sync(guild=g)
            except (discord.DiscordException, OSError) as exc:  # pragma: no cover
                logger.warning("Discord slash command sync warning: %s", exc)

        async def _flush_burst(burst: MergedDiscordBurst) -> None:
            await handle_discord_message(
                client,
                burst.target_message,
                merged_content=burst.merged_text,
                merged_attachments=burst.merged_attachments,
                merged_stickers=burst.stickers,
                reference_message=burst.reference_message,
            )

        debouncer = DiscordMessageDebouncer(_flush_burst)
        self._debouncer = debouncer

        @client.event
        async def on_message(message: Any) -> None:
            if not client.user or message.author.id == client.user.id:
                return
            async with get_db_connection() as db:
                cfg = await get_discord_runtime_config(db)
            accepted, clean_text = should_accept_discord_message(client, message, cfg)
            if not accepted:
                return
            raw_atts = list(getattr(message, "attachments", None) or [])
            raw_stickers = list(getattr(message, "stickers", None) or [])
            if not clean_text and not raw_atts and not raw_stickers:
                return
            key = (str(getattr(message.channel, "id", "")), str(getattr(message.author, "id", "")))
            await debouncer.enqueue(
                key,
                BufferedDiscordMessage(
                    message=message, clean_text=clean_text, attachments=raw_atts, stickers=raw_stickers
                ),
                debounce_ms=cfg.debounce_ms,
            )

        @client.event
        async def on_raw_reaction_add(payload: Any) -> None:
            await handle_discord_raw_reaction_add(client, payload)

        register_slash_commands(tree)
        return client, tree

    async def start(self, db: aiosqlite.Connection) -> None:
        """Start the Discord client in the background if installed, enabled, and configured."""
        if not is_discord_installed():
            self._last_error = "discord.py is not installed in the environment."
            return
        cfg = await get_discord_runtime_config(db)
        if not cfg.enabled:
            return
        if not cfg.bot_token:
            self._last_error = "Discord Bot Token is not configured."
            return

        await self.stop()
        self._last_error = None
        self._client, self._tree = self._build_client()
        self.bind_event_bus()
        discord = importlib.import_module("discord")

        async def _runner() -> None:
            try:
                await self._client.start(cfg.bot_token)
            except discord.LoginFailure as exc:
                self._last_error = f"Discord 登入失敗（Token 無效）：{exc}"
                logger.error("%s", self._last_error)
            except discord.PrivilegedIntentsRequired as exc:
                self._last_error = f"缺少 Message Content Intent 權限：{exc}"
                logger.error("%s", self._last_error)
            except asyncio.CancelledError:
                pass
            except (discord.DiscordException, OSError, RuntimeError, ValueError) as exc:
                self._last_error = f"Discord Bot 執行異常：{exc}"
                logger.error("%s", self._last_error)

        self._task = asyncio.create_task(_runner())

    async def stop(self) -> None:
        """Gracefully close Discord connection and cancel the background task."""
        if self._debouncer is not None:
            self._debouncer.cancel_all()
            self._debouncer = None
        if self._client:
            discord = importlib.import_module("discord")
            try:
                await self._client.close()
            except (discord.DiscordException, OSError) as exc:  # pragma: no cover
                logger.warning("Error closing Discord client: %s", exc)
            self._client = None
            self._tree = None
        if self._task and not self._task.done():
            self._task.cancel()
            if asyncio.iscoroutine(self._task) or isinstance(self._task, asyncio.Future):
                try:
                    await asyncio.wait_for(self._task, timeout=3.0)
                except (asyncio.CancelledError, TimeoutError):
                    pass
        self._task = None

    async def restart(self, db: aiosqlite.Connection) -> None:
        """Restart the Discord Bot with latest configuration."""
        await self.stop()
        cfg = await get_discord_runtime_config(db)
        if cfg.enabled:
            await self.start(db)

    async def send_notification(self, text: str, db: aiosqlite.Connection) -> tuple[bool, str]:
        """Send a proactive or test message to #notify or first allowlisted user via DM."""
        if not self.is_running or not self._client:
            return False, "Discord Bot 尚未啟動或尚未連線。"

        cfg = await get_discord_runtime_config(db)
        target_channel = None
        discord = importlib.import_module("discord")

        if cfg.notify_channel_id and cfg.notify_channel_id.isdigit():
            target_channel = self._client.get_channel(int(cfg.notify_channel_id))
            if not target_channel:
                try:
                    target_channel = await self._client.fetch_channel(int(cfg.notify_channel_id))
                except (discord.DiscordException, OSError, ValueError) as exc:
                    logger.warning("Failed to fetch Discord notify channel %s: %s", cfg.notify_channel_id, exc)

        if not target_channel:
            uids = parse_allowed_user_ids(cfg.allowed_user_id)
            if uids:
                first_uid = min(uids)
                try:
                    user_obj = self._client.get_user(first_uid) or await self._client.fetch_user(first_uid)
                    target_channel = user_obj.dm_channel or await user_obj.create_dm()
                except (discord.DiscordException, OSError, ValueError) as exc:
                    logger.warning("Failed to open DM with Discord user %s: %s", first_uid, exc)

        if not target_channel:
            return False, "找不到可用的推播目標（未設定有效 Notify Channel ID 或 Allowed User ID）。"

        for chunk in split_message_content(text):
            await target_channel.send(chunk)
        return True, str(getattr(target_channel, "name", getattr(target_channel, "id", "DM")))

    async def on_proactive_message(self, event: ProactiveMessageEvent) -> None:
        """EventBus callback: send single-line alert to #notify and persona bubbles to #chat."""
        if not getattr(event, "discord_push", True):
            return
        if not self.is_running or not self._client:
            return
        async with get_db_connection() as db:
            await dispatch_proactive_to_discord(self._client, db, event)

    async def send_test_notification(self, db: aiosqlite.Connection) -> TestNotifyResponse:
        """Send a test notification from the Settings panel."""
        ok, target = await self.send_notification("🔔 **W.A.S.A.T. Discord Bot 測試推播**：您的隨身通道連線已正常運作！", db)
        return TestNotifyResponse(ok=ok, message="測試推播已發送成功！" if ok else target, target=target if ok else "")


discord_bot_manager = DiscordBotManager()
