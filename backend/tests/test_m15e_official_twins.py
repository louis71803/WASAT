"""Tests for M15E: Official Castor & Pollux personas, Gate 4 28-expression upgrade, and asset downloader."""

from __future__ import annotations

import hashlib
import importlib.util
import io
import json
import sys
from pathlib import Path
from typing import Any, Self
from unittest.mock import patch

import httpx
import pytest
import respx
from app.agent.persona import build_system_prompt, ensure_default_persona, list_personas
from app.core.database import get_db_connection, init_db
from app.core.security import encrypt_secret
from app.decision.avatar_director import decide_avatar_cue
from app.llm.base import LLMClient, LLMResponse
from app.llm.factory import set_role_llm_client_override
from app.main import create_app

WASAT_ROOT = Path(__file__).resolve().parents[2]


class _StaticDecisionMock(LLMClient):
    def __init__(self, reply: str) -> None:
        self.reply = reply
        self.seen_messages: list[list[dict[str, Any]]] = []

    async def chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        temperature: float = 0.7,
        **kwargs: Any,
    ) -> LLMResponse:
        self.seen_messages.append(messages)
        return LLMResponse(content=self.reply)


def _load_downloader_module() -> Any:
    script_path = WASAT_ROOT / "tools" / "download_official_avatars.py"
    spec = importlib.util.spec_from_file_location("download_official_avatars", script_path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


@pytest.mark.asyncio
async def test_fresh_db_seeds_official_twins_with_hitl_guardrails() -> None:
    """Empty DB seeds Castor (active) & Pollux (standby), both inheriting HITL accounting guardrails."""
    await init_db()
    async with get_db_connection() as db:
        await ensure_default_persona(db)
        personas = await list_personas(db)
        assert len(personas) == 2

        castor, pollux = personas[0], personas[1]
        assert "Castor" in castor.name
        assert castor.is_active is True
        assert castor.avatar_pack_id == "official/castor"
        assert "Pollux" in pollux.name
        assert pollux.is_active is False
        assert pollux.avatar_pack_id == "official/pollux"

        castor_prompt = await build_system_prompt(db, persona_id=castor.id, include_firefly_context=False)
        pollux_prompt = await build_system_prompt(db, persona_id=pollux.id, include_firefly_context=False)
        for prompt in (castor_prompt, pollux_prompt):
            assert "Core Accounting Rules (Max 2-Turn HITL Confirmation)" in prompt
            assert "propose_transaction" in prompt


@pytest.mark.asyncio
async def test_idempotent_official_twins_import_protects_existing_personas() -> None:
    """Importing official twins into an existing DB keeps user's active persona untouched and skips duplicates."""
    await init_db()
    async with get_db_connection() as db:
        await db.execute(
            "INSERT INTO personas (name, content_md, is_active, avatar_pack_id, updated_at) "
            "VALUES ('惠惠', '# Custom Megumin\nExplosion!', 1, 'custom/megumin', datetime('now'))"
        )
        await db.commit()

    app = create_app()
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        res1 = await client.post("/api/v1/agent/personas/presets/official-twins")
        assert res1.status_code == 200
        body1 = res1.json()
        assert len(body1["created"]) == 2
        assert body1["skipped"] == []
        assert len(body1["personas"]) == 3

        by_name = {p["name"]: p for p in body1["personas"]}
        assert by_name["惠惠"]["is_active"] is True
        assert all(p["is_active"] is False for p in body1["created"])

        # Second call must be 100% idempotent
        res2 = await client.post("/api/v1/agent/personas/presets/official-twins")
        assert res2.status_code == 200
        body2 = res2.json()
        assert body2["created"] == []
        assert len(body2["skipped"]) == 2
        assert len(body2["personas"]) == 3

        # Also test skipping a user-edited persona named "Castor" without overwriting
        await client.delete(f"/api/v1/agent/personas/{by_name['Castor（卡斯托耳）']['id']}")
        custom_castor = await client.post(
            "/api/v1/agent/personas",
            json={"name": "Castor", "content_md": "# My Custom Castor", "is_active": False},
        )
        assert custom_castor.status_code == 201
        res3 = await client.post("/api/v1/agent/personas/presets/official-twins")
        assert res3.status_code == 200
        assert res3.json()["created"] == []
        assert any(p["name"] == "Castor" and p["content_md"] == "# My Custom Castor" for p in res3.json()["personas"])


@pytest.mark.asyncio
async def test_gate4_twins_28_expressions_disabled_wink_and_persona_style() -> None:
    """Gate 4 filters disabled_motions=['Wink'], preserves wink_L casing, injects persona_style, and expands heuristics."""
    await init_db()
    app = create_app()
    pollux_expressions = [
        "smile_closed", "smile", "laugh", "wink", "angry", "sad", "surprised", "shy",
        "nervous", "relieved", "smug", "unimpressed", "squeeze", "disgusted", "panic",
        "tsundere", "playful", "love", "shy_love", "starry", "teary_joy", "crying",
        "dizzy", "wink_L", "fang_happy", "yummy", "mischievous", "teary_tease",
    ]
    pollux_style = "元氣黏人、虎牙小惡魔兼應援王妹妹；聊美食偏好 yummy，慶祝偏好 fang_happy/teary_joy。"
    payload = {
        "pack_id": "official/pollux",
        "pack_name": "Pollux（妹妹）",
        "persona_style": pollux_style,
        "disabled_motions": ["Wink"],
        "expressions": [{"id": eid, "label": eid, "cue": ""} for eid in pollux_expressions],
        "motions": [
            {"id": m, "label": m, "cue": ""}
            for m in ("Nod", "Shake", "Tilt", "Flinch", "Bounce", "Droop", "Wink", "Giggle", "Bow", "TurnAway")
        ],
        "loops": ["Idle", "Listening", "Thinking", "Swaying"],
        "fx_params": [{"id": "ParamFxAngerVein", "label": "額角青筋", "cue": "生氣"}],
    }

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        put_res = await client.put("/api/v1/decision/avatar-capabilities", json=payload)
        assert put_res.status_code == 200
        saved = put_res.json()
        assert len(saved["expressions"]) == 28
        assert "Wink" not in [m["id"] for m in saved["motions"]]
        assert saved["persona_style"] == pollux_style

    # 1) System One track: receives persona_style, excludes Wink motion, preserves wink_L casing
    async with get_db_connection() as db:
        ins = await db.execute(
            "INSERT INTO llm_providers (name, provider_mode, base_url, api_key_encrypted, default_model, is_active) "
            "VALUES ('TwinsSysOne', 'openai', 'https://mock-twins.local/v1', ?, 'wasat-decision', 0)",
            (encrypt_secret("sk-twins"),),
        )
        pid = int(ins.lastrowid or 1)
        for k, v in (
            ("role_decision_provider_id", str(pid)),
            ("role_decision_model", "wasat-decision"),
            ("decision_api_protocol", "systemone"),
        ):
            await db.execute(
                "INSERT INTO app_settings (key, value, is_secret, updated_at) VALUES (?, ?, 0, datetime('now')) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (k, v),
            )
        await db.commit()

    captured: dict[str, Any] = {}
    with respx.mock(assert_all_called=False) as router:
        def _sysone_handler(request: httpx.Request) -> httpx.Response:
            captured.update(json.loads(request.content.decode("utf-8")))
            return httpx.Response(
                200,
                json={
                    "answers": {
                        "expression": {"choice": "wink_l", "probability": 0.92},
                        "motion": {"choice": "Tilt", "probability": 0.88},
                        "outer_particle": {"choice": "sparkle", "probability": 0.85},
                        "fx_ParamFxAngerVein": {"noul": 0.1},
                    }
                },
            )

        router.post("https://mock-twins.local/v1/systemone").mock(side_effect=_sysone_handler)
        async with get_db_connection() as db:
            cue = await decide_avatar_cue(db, user_text="猜猜我剛買了什麼", assistant_reply="哼哼，肯定是拉麵吧！")

    assert cue is not None
    assert cue.source == "systemone"
    assert cue.expression == "wink_L"
    assert cue.motion == "Tilt"
    assert pollux_style in captured["state"]
    assert "Wink" not in captured["questions"]["motion"]["criteria"]
    assert len(captured["questions"]["expression"]["criteria"]) == 29

    # 2) Chat JSON track: blocks disabled Wink motion while preserving persona_style and fang_happy
    mock_chat = _StaticDecisionMock(
        '{"expression":"FANG_HAPPY","motion":"Wink","outer_particle":"sparkle","confidence":0.9}'
    )
    set_role_llm_client_override("decision", mock_chat)
    async with get_db_connection() as db:
        cue_chat = await decide_avatar_cue(db, user_text="今天完成任務了", assistant_reply="太棒啦！")
    assert cue_chat is not None
    assert cue_chat.expression == "fang_happy"
    assert cue_chat.motion is None
    assert pollux_style in mock_chat.seen_messages[0][1]["content"]

    # 3) Zero-cost heuristic track: food -> yummy, milestone -> teary_joy, overload -> dizzy, tease -> mischievous (no Wink motion)
    set_role_llm_client_override("decision", None)
    async with get_db_connection() as db:
        await db.execute("DELETE FROM app_settings WHERE key LIKE 'role_decision_%'")
        await db.commit()
        c_food = await decide_avatar_cue(db, user_text="晚餐吃了拉麵", assistant_reply="聽起來超好吃！")
        c_mile = await decide_avatar_cue(db, user_text="運動打卡", assistant_reply="連勝 7 天太強了恭喜達標！")
        c_dizzy = await decide_avatar_cue(db, user_text="幫我看這份 PDF", assistant_reply="好多頁看得好暈眼花啦")
        c_tease = await decide_avatar_cue(db, user_text="我沒偷懶", assistant_reply="嘻嘻，被我抓包偷懶了吧！")

    assert c_food is not None and c_food.expression == "yummy" and c_food.motion == "Tilt"
    assert c_mile is not None and c_mile.expression == "teary_joy" and c_mile.motion == "Bounce"
    assert c_dizzy is not None and c_dizzy.expression == "dizzy" and c_dizzy.motion == "Shake"
    assert c_tease is not None and c_tease.expression == "mischievous" and c_tease.motion in ("Giggle", "Tilt")


def test_official_avatar_downloader_manifest_and_checksum(tmp_path: Path) -> None:
    """Verify official downloader manifest, URL builder, SHA-256 verification, and atomic write (offline)."""
    mod = _load_downloader_module()
    assert len(mod.OFFICIAL_AVATAR_MANIFEST) == 2
    names = [a.filename for a in mod.OFFICIAL_AVATAR_MANIFEST]
    assert names == ["castor.iki", "pollux.iki"]
    for asset in mod.OFFICIAL_AVATAR_MANIFEST:
        assert len(asset.sha256) == 64
        url = mod.build_asset_url(asset.filename, repo="owner/wasat", tag="assets-twins-v1")
        assert url == f"https://github.com/owner/wasat/releases/download/assets-twins-v1/{asset.filename}"

    sample_bytes = b'{"version":1,"name":"castor_test"}'
    sample_hash = hashlib.sha256(sample_bytes).hexdigest()
    test_asset = mod.OfficialAvatarAsset(
        filename="castor.iki",
        display_name="Castor",
        sha256=sample_hash,
        expected_bytes=len(sample_bytes),
    )

    class _FakeResponse(io.BytesIO):
        def __enter__(self) -> Self:
            return self

        def __exit__(self, *args: object) -> None:
            self.close()

    with patch.object(mod.urllib.request, "urlopen", return_value=_FakeResponse(sample_bytes)):
        status1 = mod.download_asset(test_asset, target_dir=tmp_path, base_url="https://mirror.local/assets")
    assert status1 == "downloaded"
    assert mod.verify_asset_checksum(tmp_path / "castor.iki", sample_hash) is True

    # Already verified -> skipped without network call
    status2 = mod.download_asset(test_asset, target_dir=tmp_path, base_url="https://mirror.local/assets")
    assert status2 == "skipped"

    # Bad checksum -> raises ValueError and cleans up .part file
    bad_asset = mod.OfficialAvatarAsset("pollux.iki", "Pollux", "0" * 64, len(sample_bytes))
    with (
        patch.object(mod.urllib.request, "urlopen", return_value=_FakeResponse(sample_bytes)),
        pytest.raises(ValueError, match="SHA-256 mismatch"),
    ):
        mod.download_asset(bad_asset, target_dir=tmp_path, base_url="https://mirror.local/assets")
    assert not (tmp_path / "pollux.iki").exists()
    assert not (tmp_path / "pollux.iki.part").exists()
