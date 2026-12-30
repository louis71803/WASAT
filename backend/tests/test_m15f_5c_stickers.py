"""M15F-5C regression tests: meme_sticker intake, EMA engine, online GIF, SSE, Discord, forget & AST."""

from __future__ import annotations

import ast
import json
from datetime import UTC, datetime, timedelta
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, patch

import httpx
import pytest
import respx
from app.agent.attachments import (
    get_attachment_by_id,
    purge_expired_attachments,
    save_uploaded_attachment,
    set_attachments_dir_override,
)
from app.agent.forget_service import execute_forget_plan, plan_forget_memory
from app.agent.loop import stream_agent_chat
from app.agent.schemas import ChatResponse
from app.agent.vision_bridge import prepare_multimodal_turn
from app.channels.discord.message_handler import handle_discord_message
from app.channels.discord.reactions import (
    handle_discord_raw_reaction_add,
    is_bot_sticker_message,
)
from app.core.database import get_db_connection, init_db
from app.llm.base import LLMClient, LLMResponse
from app.llm.factory import set_llm_client_override
from app.main import app
from app.stickers.catalog import (
    list_stickers,
    resolve_collected_sticker_path,
    save_uploaded_sticker,
    set_static_stickers_root_override,
    set_stickers_dir_override,
    sync_static_sticker_dirs,
)
from app.stickers.config import get_sticker_config, update_sticker_config
from app.stickers.ema import (
    compute_sticker_policy,
    should_suppress_sticker,
    update_ema_for_feedback,
    update_ema_for_user_turn,
)
from app.stickers.schemas import StickerConfigUpdate
from app.stickers.selector import search_online_gif
from PIL import Image


def _make_png_bytes(color: tuple[int, int, int] = (230, 120, 90)) -> bytes:
    buf = BytesIO()
    Image.new("RGB", (64, 64), color).save(buf, format="PNG")
    return buf.getvalue()


class _StubLLM(LLMClient):
    def __init__(self, reply: str) -> None:
        self._reply = reply

    async def chat(self, messages: list[Any], tools: list[dict[str, Any]] | None = None, temperature: float = 0.7) -> LLMResponse:
        _ = (messages, tools, temperature)
        return LLMResponse(content=self._reply, tool_calls=[])


@pytest.fixture(autouse=True)
def isolated_sticker_dirs(tmp_path: Path):
    att_dir = tmp_path / "attachments"
    stk_dir = tmp_path / "stickers_data"
    static_dir = tmp_path / "static_stickers"
    (static_dir / "official").mkdir(parents=True, exist_ok=True)
    (static_dir / "custom").mkdir(parents=True, exist_ok=True)
    set_attachments_dir_override(att_dir)
    set_stickers_dir_override(stk_dir)
    set_static_stickers_root_override(static_dir)
    try:
        yield att_dir, stk_dir, static_dir
    finally:
        set_attachments_dir_override(None)
        set_stickers_dir_override(None)
        set_static_stickers_root_override(None)


@pytest.mark.asyncio
async def test_meme_sticker_vision_auto_collect_and_retention(isolated_test_env: Path) -> None:
    """Vision classifying meme_sticker auto-collects original file and pins attachment against 30d purge."""
    await init_db(isolated_test_env)
    vision_out = (
        "[CATEGORY: meme_sticker]\n"
        "[MEME_TAGS: 笑死, 貓咪 | MOOD: laugh, unimpressed]\n"
        "一隻翻白眼的大笑貓咪梗圖。"
    )
    async with get_db_connection(isolated_test_env) as db:
        att = await save_uploaded_attachment(
            db, filename="cat_lol.png", raw_bytes=_make_png_bytes(), content_type="image/png"
        )
        with (
            patch("app.agent.vision_bridge._is_same_vision_and_chat_model", AsyncMock(return_value=False)),
            patch("app.agent.vision_bridge.get_llm_client_for_role", AsyncMock(return_value=_StubLLM(vision_out))),
        ):
            prepared = await prepare_multimodal_turn(db, "你看這張", [att])

        assert prepared.vision_used is True
        assert "[MEME_TAGS:" not in prepared.augmented_user_text
        refreshed = await get_attachment_by_id(db, att.id)
        assert refreshed is not None
        assert refreshed.file_category == "meme_sticker"
        assert refreshed.is_pinned is True

        stickers = await list_stickers(db, source="collected")
        assert len(stickers) == 1
        assert "笑死" in stickers[0].tags and "貓咪" in stickers[0].tags
        assert "laugh" in stickers[0].moods and "unimpressed" in stickers[0].moods
        disk = resolve_collected_sticker_path(stickers[0].storage_path)
        assert disk is not None and disk.exists()

        purge_res = await purge_expired_attachments(db, now_utc=datetime.now(UTC) + timedelta(days=45))
        assert purge_res["purged_count"] == 0
        after_purge = await get_attachment_by_id(db, att.id)
        assert after_purge is not None and after_purge.file_deleted_at is None


@pytest.mark.asyncio
async def test_ema_adaptive_policy_and_suppression(isolated_test_env: Path) -> None:
    """3 meme turns cross 0.22 (cooldown 8->1, prob 0.08->0.60), text decays, feedback & suppression work."""
    await init_db(isolated_test_env)
    async with get_db_connection(isolated_test_env) as db:
        assert compute_sticker_policy("adaptive", 0.05) == (8, 0.08)
        ema = 0.05
        for _ in range(3):
            ema = await update_ema_for_user_turn(db, user_sent_meme=True)
        assert ema >= 0.22
        assert compute_sticker_policy("adaptive", ema) == (1, 0.60)

        decayed = await update_ema_for_user_turn(db, user_sent_meme=False)
        assert decayed < ema

        boosted = await update_ema_for_feedback(db, positive=True)
        assert boosted == min(1.0, round(decayed + 0.08, 4))
        halved = await update_ema_for_feedback(db, positive=False)
        assert halved == round(boosted * 0.5, 4)

    assert should_suppress_sticker(user_mood_energy="tired_low", used_tool_names=[], explicit_request=False) is True
    assert should_suppress_sticker(user_mood_energy="stressed", used_tool_names=[], explicit_request=False) is True
    assert should_suppress_sticker(user_mood_energy="neutral", used_tool_names=["propose_transaction"], explicit_request=False) is True
    assert should_suppress_sticker(user_mood_energy="neutral", used_tool_names=["plan_forget_memory"], explicit_request=False) is True
    assert should_suppress_sticker(user_mood_energy="tired_low", used_tool_names=["propose_transaction"], explicit_request=True) is False


@pytest.mark.asyncio
async def test_sse_stream_history_restore_and_online_giphy_unrestricted(
    isolated_test_env: Path, isolated_sticker_dirs: tuple[Path, Path, Path]
) -> None:
    """SSE emits assistant_sticker, history GET restores it, and GIPHY filter=off sends rating=r."""
    _, _, static_dir = isolated_sticker_dirs
    (static_dir / "custom" / "無語_貓咪_laugh.png").write_bytes(_make_png_bytes())

    await init_db(isolated_test_env)
    set_llm_client_override(_StubLLM("哈哈這張真的笑死！"))

    events: list[tuple[str, dict[str, Any]]] = []
    async with get_db_connection(isolated_test_env) as db:
        await sync_static_sticker_dirs(db)
        async for frame in stream_agent_chat(db, user_message="快發一張梗圖給我笑死"):
            lines = [ln for ln in frame.strip().split("\n") if ln]
            events.append((lines[0].replace("event: ", "").strip(), json.loads(lines[1].replace("data: ", ""))))

    ev_names = [name for name, _ in events]
    assert "assistant_sticker" in ev_names
    sticker_ev = next(payload for name, payload in events if name == "assistant_sticker")
    done_ev = next(payload for name, payload in events if name == "done")
    assert sticker_ev["sticker"]["source"] == "custom"
    assert done_ev["sticker"]["url"] == sticker_ev["sticker"]["url"]

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        detail_res = await client.get(f"/api/v1/agent/conversations/{done_ev['conversation_id']}")
        assert detail_res.status_code == 200
        asst_msgs = [m for m in detail_res.json()["messages"] if m["role"] == "assistant"]
        assert len(asst_msgs) == 1
        assert asst_msgs[0]["sticker"]["url"] == sticker_ev["sticker"]["url"]

    # Test GIPHY with content_filter="off" -> rating="r" (never hard-locked)
    async with get_db_connection(isolated_test_env) as db:
        await update_sticker_config(
            db,
            StickerConfigUpdate(
                online_provider="giphy",
                online_api_key="giphy-test-key",
                online_content_filter="off",
            ),
        )
        with respx.mock(assert_all_called=True) as mock:
            route = mock.get("https://api.giphy.com/v1/gifs/search").mock(
                return_value=httpx.Response(
                    200,
                    json={"data": [{"title": "cat gif", "images": {"fixed_height": {"url": "https://media.giphy.com/cat.gif"}}}]},
                )
            )
            gif = await search_online_gif(db, "laughing cat")
        assert gif is not None
        assert gif.source == "online_gif"
        assert gif.url == "https://media.giphy.com/cat.gif"
        assert route.calls[0].request.url.params["rating"] == "r"


@pytest.mark.asyncio
async def test_discord_sticker_delivery_reaction_ema_and_safe_forget(isolated_test_env: Path) -> None:
    """Discord sends local sticker via discord.File, Emoji feedback updates EMA, safe forget cleans stickers."""
    await init_db(isolated_test_env)
    async with get_db_connection(isolated_test_env) as db:
        saved = await save_uploaded_sticker(
            db, filename="前任秘密梗圖.png", raw_bytes=_make_png_bytes(), content_type="image/png", tags=["前任", "秘密"]
        )
        disk_path = resolve_collected_sticker_path(saved.storage_path)
        assert disk_path is not None and disk_path.exists()
        await db.execute(
            "INSERT OR REPLACE INTO app_settings (key, value, is_secret) VALUES ('discord_allowed_user_id', '42', 0)"
        )
        await db.execute(
            "INSERT OR REPLACE INTO app_settings (key, value, is_secret) VALUES ('discord_chat_channel_id', '100', 0)"
        )
        await db.commit()

    sent_kwargs: list[dict[str, Any]] = []

    class _DummyTyping:
        async def __aenter__(self) -> None:
            return None

        async def __aexit__(self, *args: object) -> None:
            return None

    async def _fake_send(*args: Any, **kwargs: Any) -> Any:
        sent_kwargs.append({"args": args, "kwargs": kwargs})
        return SimpleNamespace(id=9900 + len(sent_kwargs))

    channel = SimpleNamespace(id=100, type="text", typing=lambda: _DummyTyping(), send=_fake_send)
    msg = SimpleNamespace(
        id=501,
        author=SimpleNamespace(id=42),
        channel=channel,
        content="發一張梗圖給我",
        mentions=[],
        attachments=[],
        reference=None,
        reply=AsyncMock(return_value=SimpleNamespace(id=9900)),
    )
    bot_client = SimpleNamespace(user=SimpleNamespace(id=1))
    stub_resp = ChatResponse(
        conversation_id=1,
        reply="接招！",
        bubbles=["接招！"],
        assistant_message_id=10,
        steps_used=1,
        sticker={
            "sticker_id": saved.id,
            "source": "collected",
            "title": "前任",
            "url": saved.url,
            "mime_type": "image/png",
            "local_path": str(disk_path),
        },
    )
    with patch("app.channels.discord.message_handler.run_agent_chat_sync", AsyncMock(return_value=stub_resp)):
        await handle_discord_message(bot_client, msg)

    assert any("file" in item["kwargs"] for item in sent_kwargs)
    sticker_discord_id = 9901
    assert is_bot_sticker_message(sticker_discord_id) is True

    async with get_db_connection(isolated_test_env) as db:
        before_cfg = await get_sticker_config(db)
        before_ema = before_cfg.user_ema

    ok_pos = await handle_discord_raw_reaction_add(
        bot_client, SimpleNamespace(user_id=42, message_id=sticker_discord_id, emoji="😂", message_author_id=1)
    )
    assert ok_pos is True
    async with get_db_connection(isolated_test_env) as db:
        after_pos = (await get_sticker_config(db)).user_ema
    assert after_pos == min(1.0, round(before_ema + 0.08, 4))

    ok_neg = await handle_discord_raw_reaction_add(
        bot_client, SimpleNamespace(user_id=42, message_id=sticker_discord_id, emoji="👎", message_author_id=1)
    )
    assert ok_neg is True
    async with get_db_connection(isolated_test_env) as db:
        after_neg = (await get_sticker_config(db)).user_ema
        assert after_neg == round(after_pos * 0.5, 4)

        # Two-stage safe forget cleans matching sticker_assets and collected disk file
        plan = await plan_forget_memory(db, topic="前任秘密")
        assert plan["counts"].get("stickers") == 1
        res = await execute_forget_plan(db, plan["plan_token"], confirmed=True)
        assert res["status"] == "completed"
        assert res["deleted_counts"].get("stickers") == 1
        assert await list_stickers(db) == []
        assert not disk_path.exists()


def test_stickers_ast_boundaries_and_forbidden_terms() -> None:
    """stickers/ imports ONLY core/ & stickers/; agent/ has zero forbidden substring; channels/ zero decision."""
    app_root = Path(__file__).resolve().parents[1] / "app"
    forbidden_for_stickers = (
        "app.agent", "app.decision", "app.llm", "app.proactive",
        "app.presence", "app.channels", "app.web_radar", "app.memory_consolidation",
    )
    for py_file in (app_root / "stickers").glob("*.py"):
        tree = ast.parse(py_file.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module:
                assert not any(node.module.startswith(f) for f in forbidden_for_stickers), (
                    f"{py_file.name} imports forbidden module {node.module}"
                )
            elif isinstance(node, ast.Import):
                for alias in node.names:
                    assert not any(alias.name.startswith(f) for f in forbidden_for_stickers)

    for py_file in (app_root / "agent").glob("*.py"):
        assert "memory_consolidation" not in py_file.read_text(encoding="utf-8"), py_file.name

    for py_file in (app_root / "channels").rglob("*.py"):
        tree = ast.parse(py_file.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module:
                assert not node.module.startswith("app.decision"), f"{py_file.name} imports decision"
