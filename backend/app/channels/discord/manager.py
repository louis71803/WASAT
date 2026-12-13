"""Async Discord Bot lifecycle manager (FastAPI Event Loop, allowlist guard, EventBus proactive push)."""

import asyncio
import importlib
import importlib.util
import logging
from typing import Any

import aiosqlite

from app.agent.loop import run_agent_chat_sync
from app.channels.discord.commands import register_slash_commands
from app.channels.discord.config import (
    get_discord_runtime_config,
    get_masked_discord_config,
    is_user_allowed,
    parse_allowed_user_ids,
)
from app.channels.discord.schemas import DiscordStatusResponse, TestNotifyResponse
from app.channels.discord.views import build_draft_embed, create_draft_confirm_view
from app.core.database import get_db_connection
from app.core.events import ProactiveMessageEvent, UserRepliedEvent, event_bus

logger = logging.getLogger("channels.discord")


def is_discord_installed() -> bool:
    """Check if discord.py is installed in the current environment without importing it."""
    return importlib.util.find_spec("discord") is not None


def split_message_content(text: str, limit: int = 1950) -> list[str]:
    """Split long agent replies into chunks <= 2000 chars to satisfy Discord message length limits."""
    cleaned = text.strip()
    if not cleaned:
        return ["（無回覆內容）"]
    if len(cleaned) <= limit:
        return [cleaned]
    chunks: list[str] = []
    lines = cleaned.split("\n")
    cur = ""
    for ln in lines:
        candidate = f"{cur}\n{ln}" if cur else ln
        if len(candidate) <= limit:
            cur = candidate
        else:
            if cur:
                chunks.append(cur)
            while len(ln) > limit:
                chunks.append(ln[:limit])
                ln = ln[limit:]
            cur = ln
    if cur:
        chunks.append(cur)
    return chunks


async def _resolve_discord_conversation(db: aiosqlite.Connection) -> int:
    """Find the active unarchived Discord conversation thread, or create one."""
    cur = await db.execute(
        "SELECT id FROM conversations WHERE channel = 'discord' AND is_archived = 0 ORDER BY updated_at DESC, id DESC LIMIT 1"
    )
    row = await cur.fetchone()
    if row:
        return int(row["id"])
    ins = await db.execute(
        """
        INSERT INTO conversations (title, channel, is_archived, created_at, updated_at)
        VALUES ('Discord 對話', 'discord', 0, datetime('now'), datetime('now'))
        """
    )
    await db.commit()
    return ins.lastrowid or 1


class DiscordBotManager:
    """Manages the background discord.Client life-cycle within FastAPI's async event loop."""

    def __init__(self) -> None:
        self._client: Any = None
        self._tree: Any = None
        self._task: asyncio.Task[None] | None = None
        self._last_error: str | None = None
        self._event_bus_bound: bool = False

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

        @client.event
        async def on_message(message: Any) -> None:
            if not client.user or message.author.id == client.user.id:
                return

            async with get_db_connection() as db:
                cfg = await get_discord_runtime_config(db)
            if not is_user_allowed(message.author.id, cfg.allowed_user_id):
                return

            is_dm = getattr(message.channel, "type", None) and str(message.channel.type) == "private"
            is_designated = cfg.chat_channel_id and str(message.channel.id) == cfg.chat_channel_id
            is_mentioned = client.user in message.mentions

            if not (is_dm or is_designated or is_mentioned):
                return

            clean_text = message.content.replace(f"<@{client.user.id}>", "").strip()
            if not clean_text:
                return

            async with message.channel.typing(), get_db_connection() as db:
                conv_id = await _resolve_discord_conversation(db)
                # Notify EventBus that user replied, immediately clearing transient notifications on terminals
                await event_bus.publish(UserRepliedEvent(channel="discord", conversation_id=conv_id))
                chat_resp = await run_agent_chat_sync(
                    db,
                    user_message=clean_text,
                    conversation_id=conv_id,
                    channel="discord",
                )

            chunks = split_message_content(chat_resp.reply)
            for idx, chunk in enumerate(chunks):
                is_last = idx == len(chunks) - 1
                if is_last and chat_resp.transaction_drafts:
                    for d_idx, draft in enumerate(chat_resp.transaction_drafts):
                        embed = build_draft_embed(draft)
                        view = create_draft_confirm_view(draft)
                        if d_idx == 0:
                            await message.reply(chunk, embed=embed, view=view, mention_author=False)
                        else:
                            await message.channel.send(embed=embed, view=view)
                else:
                    await message.reply(chunk, mention_author=False)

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
                self._last_error = f"缺少 Message Content Intent 權限（請至 Discord Developer Portal 開啟）：{exc}"
                logger.error("%s", self._last_error)
            except asyncio.CancelledError:
                pass
            except (discord.DiscordException, OSError, RuntimeError, ValueError) as exc:
                self._last_error = f"Discord Bot 執行異常：{exc}"
                logger.error("%s", self._last_error)

        self._task = asyncio.create_task(_runner())

    async def stop(self) -> None:
        """Gracefully close Discord connection and cancel the background task."""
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
        """Send a proactive or test message to notify_channel_id or first allowlisted user via DM."""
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
        """EventBus callback: push persona proactive companion greetings to Discord."""
        if not self.is_running:
            return
        async with get_db_connection() as db:
            await self.send_notification(f"✨ **{event.rule_name}**\n{event.content}", db)

    async def send_test_notification(self, db: aiosqlite.Connection) -> TestNotifyResponse:
        """Send a test notification from the Settings panel."""
        ok, target = await self.send_notification("🔔 **W.A.S.A.T. Discord Bot 測試推播**：您的隨身通道連線已正常運作！", db)
        return TestNotifyResponse(
            ok=ok,
            message="測試推播已發送成功！" if ok else target,
            target=target if ok else "",
        )


discord_bot_manager = DiscordBotManager()
