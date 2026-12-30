"""M15F-5C.2 regression tests: Discord native stickers, GIF picker previews, animated frame extraction & AST."""

from __future__ import annotations

import ast
import base64
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, patch

import httpx
import pytest
import respx
from app.agent.attachment_media import (
    encode_image_file_as_data_uri,
    select_representative_frame,
)
from app.agent.attachments import (
    get_attachment_by_id,
    resolve_attachment_disk_path,
    save_uploaded_attachment,
    set_attachments_dir_override,
)
from app.agent.schemas import ChatResponse
from app.agent.tool_selector import collect_active_state_locks
from app.channels.discord.debounce import (
    BufferedDiscordMessage,
    DiscordMessageDebouncer,
    MergedDiscordBurst,
)
from app.channels.discord.message_handler import handle_discord_message
from app.channels.discord.sticker_intake import (
    collect_discord_stickers_and_gifs,
    download_safe_gif_preview,
    extract_gif_slug_hint,
)
from app.core.database import get_db_connection, init_db
from PIL import Image, ImageDraw, ImageStat


def _make_png_bytes(color: tuple[int, int, int] = (230, 120, 90)) -> bytes:
    buf = BytesIO()
    Image.new("RGB", (64, 64), color).save(buf, format="PNG")
    return buf.getvalue()


def _make_blank_first_frame_gif_bytes() -> bytes:
    """Create a 3-frame animated GIF: frame 0 solid black, frames 1-2 rich high-contrast shapes."""
    f0 = Image.new("RGB", (64, 64), (0, 0, 0))
    f1 = Image.new("RGB", (64, 64), (245, 235, 220))
    d1 = ImageDraw.Draw(f1)
    d1.rectangle([6, 6, 30, 58], fill=(217, 119, 87))
    d1.ellipse([32, 10, 58, 54], fill=(40, 90, 180))
    f2 = Image.new("RGB", (64, 64), (30, 30, 30))
    d2 = ImageDraw.Draw(f2)
    d2.rectangle([10, 10, 54, 54], fill=(255, 220, 60))
    buf = BytesIO()
    f0.save(buf, format="GIF", save_all=True, append_images=[f1, f2], duration=80, loop=0)
    return buf.getvalue()


@pytest.fixture(autouse=True)
def isolated_att_dir(tmp_path: Path):
    att_dir = tmp_path / "attachments"
    set_attachments_dir_override(att_dir)
    try:
        yield att_dir
    finally:
        set_attachments_dir_override(None)


@pytest.mark.asyncio
async def test_discord_native_png_and_lottie_stickers_pipeline(isolated_test_env: Path) -> None:
    """Sticker-only messages pass debounce, save PNG to attachment_ids, guard react_only, and handle Lottie."""
    await init_db(isolated_test_env)
    async with get_db_connection(isolated_test_env) as db:
        await db.execute(
            "INSERT OR REPLACE INTO app_settings (key, value, is_secret) VALUES ('discord_allowed_user_id', '42', 0)"
        )
        await db.execute(
            "INSERT OR REPLACE INTO app_settings (key, value, is_secret) VALUES ('discord_chat_channel_id', '100', 0)"
        )
        await db.commit()

    png_bytes = _make_png_bytes()
    png_sticker = SimpleNamespace(
        name="大笑貓咪",
        format=SimpleNamespace(name="png"),
        read=AsyncMock(return_value=png_bytes),
        url="https://cdn.discordapp.com/stickers/12345.png",
    )
    lottie_sticker = SimpleNamespace(
        name="波動拳",
        format=SimpleNamespace(name="lottie"),
        read=AsyncMock(return_value=b"{}"),
        url="https://cdn.discordapp.com/stickers/99999.json",
    )

    flushed: list[MergedDiscordBurst] = []

    async def _on_flush(burst: MergedDiscordBurst) -> None:
        flushed.append(burst)

    debouncer = DiscordMessageDebouncer(_on_flush)
    dummy_msg = SimpleNamespace(id=701, content="", attachments=[], stickers=[png_sticker], reference=None)
    await debouncer.enqueue(("100", "42"), BufferedDiscordMessage(message=dummy_msg, clean_text="", attachments=[], stickers=[png_sticker]), debounce_ms=0)
    assert len(flushed) == 1
    assert flushed[0].stickers == [png_sticker]

    class _DummyTyping:
        async def __aenter__(self) -> None:
            return None

        async def __aexit__(self, *args: object) -> None:
            return None

    channel = SimpleNamespace(id=100, type="text", typing=lambda: _DummyTyping(), send=AsyncMock(return_value=SimpleNamespace(id=8801)))
    incoming = SimpleNamespace(
        id=702,
        author=SimpleNamespace(id=42),
        channel=channel,
        content="",
        mentions=[],
        attachments=[],
        embeds=[],
        stickers=[png_sticker, lottie_sticker],
        reference=None,
        reply=AsyncMock(return_value=SimpleNamespace(id=8800)),
    )
    bot_client = SimpleNamespace(user=SimpleNamespace(id=1))
    captured_react_kwargs: dict[str, Any] = {}
    captured_chat_kwargs: dict[str, Any] = {}

    async def _spy_react(db: Any, **kwargs: Any) -> Any:
        _ = db
        captured_react_kwargs.update(kwargs)
        return SimpleNamespace(react_only=False, emoji="")

    async def _spy_chat(db: Any, **kwargs: Any) -> ChatResponse:
        _ = db
        captured_chat_kwargs.update(kwargs)
        return ChatResponse(conversation_id=1, reply="這張貼圖超好笑！", bubbles=["這張貼圖超好笑！"], steps_used=1)

    with (
        patch("app.channels.discord.message_handler.evaluate_discord_react_only", side_effect=_spy_react),
        patch("app.channels.discord.message_handler.run_agent_chat_sync", side_effect=_spy_chat),
    ):
        await handle_discord_message(bot_client, incoming)

    assert captured_react_kwargs.get("has_attachments") is True
    assert len(captured_chat_kwargs.get("attachment_ids") or []) == 1
    assert "大笑貓咪" in str(captured_chat_kwargs.get("user_message"))
    assert "波動拳（Lottie 格式）" in str(captured_chat_kwargs.get("user_message"))


@pytest.mark.asyncio
async def test_gif_picker_embed_refresh_ssrf_guard_and_tool_selector(isolated_test_env: Path) -> None:
    """Tenor URL refreshes embeds once, downloads via allowlist, blocks SSRF/redirects, and skips web_search lock."""
    await init_db(isolated_test_env)
    gif_bytes = _make_blank_first_frame_gif_bytes()
    tenor_url = "https://tenor.com/view/megumin-explosion-12345"

    embed_obj = SimpleNamespace(
        type="gifv",
        image=SimpleNamespace(proxy_url=None, url="https://media.tenor.com/abc/megumin.gif"),
        thumbnail=None,
    )
    refreshed_msg = SimpleNamespace(id=555, content=tenor_url, embeds=[embed_obj])
    fetch_mock = AsyncMock(return_value=refreshed_msg)
    msg = SimpleNamespace(
        id=555,
        content=tenor_url,
        embeds=[],
        stickers=[],
        channel=SimpleNamespace(fetch_message=fetch_mock),
    )

    async with get_db_connection(isolated_test_env) as db:
        with respx.mock(assert_all_called=True) as mock:
            mock.get("https://media.tenor.com/abc/megumin.gif").mock(
                return_value=httpx.Response(200, content=gif_bytes, headers={"content-type": "image/gif"})
            )
            att_ids, cleaned, had_visual = await collect_discord_stickers_and_gifs(
                db, message=msg, raw_text=tenor_url, stickers=[], conv_id=None
            )

        assert fetch_mock.await_count == 1
        assert had_visual is True
        assert len(att_ids) == 1
        assert cleaned == "[傳送了一張 GIF 動圖]"
        assert "tenor.com" not in cleaned
        saved = await get_attachment_by_id(db, att_ids[0])
        assert saved is not None and saved.mime_type == "image/gif"
        disk = resolve_attachment_disk_path(saved.storage_path)
        with Image.open(disk) as stored_gif:
            assert int(getattr(stored_gif, "n_frames", 1)) == 3

        # SSRF, disallowed domain, and 302 redirect to evil host must all return None
        assert await download_safe_gif_preview("http://127.0.0.1:8000/secret.png") is None
        assert await download_safe_gif_preview("https://evil.example.com/a.gif") is None
        with respx.mock(assert_all_called=True) as mock:
            mock.get("https://media.tenor.com/redir.gif").mock(
                return_value=httpx.Response(302, headers={"location": "https://evil.example.com/steal.gif"})
            )
            assert await download_safe_gif_preview("https://media.tenor.com/redir.gif") is None

        # Degraded fallback replaces Tenor URL with readable slug hint when download fails
        bad_embed = SimpleNamespace(
            type="gifv",
            image=SimpleNamespace(proxy_url=None, url="https://evil.example.com/blocked.gif"),
            thumbnail=None,
        )
        bad_msg = SimpleNamespace(id=556, content=tenor_url, embeds=[bad_embed], stickers=[], channel=SimpleNamespace())
        att_ids_bad, cleaned_bad, had_visual_bad = await collect_discord_stickers_and_gifs(
            db, message=bad_msg, raw_text=tenor_url, stickers=[], conv_id=None
        )
        assert att_ids_bad == []
        assert had_visual_bad is True
        assert cleaned_bad == "[GIF 動圖：megumin explosion]"
        assert extract_gif_slug_hint(tenor_url) == "megumin explosion"

        # tool_selector must NOT lock web_search for pure Tenor/GIF CDN URLs, but MUST lock regular URLs
        await db.execute(
            "INSERT OR REPLACE INTO app_settings (key, value, is_secret) VALUES ('web_radar_enabled', 'true', 0)"
        )
        await db.commit()
        locked_gif, _ = await collect_active_state_locks(db, 1, [], [], user_message=tenor_url)
        assert "web_search" not in locked_gif
        locked_web, _ = await collect_active_state_locks(db, 1, [], [], user_message="幫我看 https://example.com/news")
        assert "web_search" in locked_web


@pytest.mark.asyncio
async def test_animated_gif_blank_first_frame_selection_preserves_original(isolated_test_env: Path) -> None:
    """select_representative_frame skips solid-black frame 0; Vision gets non-blank JPEG while disk keeps 3-frame GIF."""
    await init_db(isolated_test_env)
    gif_bytes = _make_blank_first_frame_gif_bytes()

    with Image.open(BytesIO(gif_bytes)) as anim:
        rep = select_representative_frame(anim)
        rep_stddev = float(ImageStat.Stat(rep.convert("L")).stddev[0])
        assert rep_stddev >= 20.0

    async with get_db_connection(isolated_test_env) as db:
        saved = await save_uploaded_attachment(
            db, filename="fade_in.gif", raw_bytes=gif_bytes, content_type="image/gif"
        )
    disk_path = resolve_attachment_disk_path(saved.storage_path)
    with Image.open(disk_path) as on_disk:
        assert getattr(on_disk, "is_animated", False) is True
        assert int(getattr(on_disk, "n_frames", 1)) == 3

    data_uri = encode_image_file_as_data_uri(disk_path, mime_type="image/gif")
    assert data_uri.startswith("data:image/jpeg;base64,")
    decoded = base64.b64decode(data_uri.split(",", 1)[1])
    with Image.open(BytesIO(decoded)) as vision_img:
        assert float(ImageStat.Stat(vision_img.convert("L")).stddev[0]) >= 20.0


def test_m15f_5c_2_ast_boundaries() -> None:
    """channels/ must never import decision/ or web_radar/; agent/ must never mention memory_consolidation."""
    app_root = Path(__file__).resolve().parents[1] / "app"
    for py_file in (app_root / "channels").rglob("*.py"):
        tree = ast.parse(py_file.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module:
                assert not node.module.startswith(("app.decision", "app.web_radar")), (
                    f"{py_file.name} imports forbidden module {node.module}"
                )
            elif isinstance(node, ast.Import):
                for alias in node.names:
                    assert not alias.name.startswith(("app.decision", "app.web_radar"))

    for py_file in (app_root / "agent").glob("*.py"):
        assert "memory_consolidation" not in py_file.read_text(encoding="utf-8"), py_file.name
