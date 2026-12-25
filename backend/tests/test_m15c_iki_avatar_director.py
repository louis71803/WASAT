"""Tests for M15C-Iki-2: Decision Gate 4 Avatar Director & dynamic .iki capability expansion."""

from __future__ import annotations

import json
from typing import Any

import httpx
import pytest
import respx
from app.core.database import get_db_connection, init_db
from app.core.security import encrypt_secret
from app.decision.avatar_director import decide_avatar_cue
from app.decision.service import get_recent_traces
from app.llm.base import LLMClient, LLMResponse
from app.llm.factory import set_llm_client_override, set_role_llm_client_override
from app.main import create_app
from app.proactive.helpers import resolve_proactive_avatar_mood


class _StaticMockLLM(LLMClient):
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


async def _configure_systemone_decision_role(model: str = "wasat-decision") -> None:
    await init_db()
    async with get_db_connection() as db:
        ins = await db.execute(
            """
            INSERT INTO llm_providers (name, provider_mode, base_url, api_key_encrypted, default_model, is_active)
            VALUES ('MockDecision', 'openai', 'https://mock-decision.local/v1', ?, ?, 0)
            """,
            (encrypt_secret("sk-mock-decision"), model),
        )
        pid = int(ins.lastrowid or 1)
        for k, v in (
            ("role_decision_provider_id", str(pid)),
            ("role_decision_model", model),
            ("decision_api_protocol", "auto"),
        ):
            await db.execute(
                "INSERT INTO app_settings (key, value, is_secret, updated_at) VALUES (?, ?, 0, datetime('now')) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (k, v),
            )
        await db.commit()


@pytest.mark.asyncio
async def test_dynamic_capabilities_expansion_and_whitelist_guard() -> None:
    """Custom .iki expressions/motions dynamically flow into System One & Chat JSON while blocking hallucinations."""
    await init_db()
    app = create_app()
    custom_payload = {
        "pack_id": "custom/future_char",
        "pack_name": "未來擴充角色",
        "expressions": [
            {"id": "smile", "label": "微笑", "cue": "開心回應"},
            {"id": "starry_eyes", "label": "星星眼", "cue": "極度興奮期待"},
            {"id": "crying_laugh", "label": "", "cue": ""},
        ],
        "motions": [
            {"id": "Nod", "label": "點頭", "cue": "同意確認"},
            {"id": "Spin", "label": "轉圈", "cue": "開心原地轉圈"},
        ],
        "loops": ["Listening", "Thinking"],
        "fx_params": [{"id": "ParamFxSweatSingle", "label": "冷汗(單)", "cue": "尷尬冒汗"}],
    }

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        put_res = await client.put("/api/v1/decision/avatar-capabilities", json=custom_payload)
        assert put_res.status_code == 200
        saved = put_res.json()
        assert saved["pack_id"] == "custom/future_char"
        assert "Idle" in saved["loops"]
        auto_item = next(e for e in saved["expressions"] if e["id"] == "crying_laugh")
        assert "crying_laugh" in auto_item["cue"]

        get_res = await client.get("/api/v1/decision/avatar-capabilities")
        assert get_res.status_code == 200
        assert len(get_res.json()["expressions"]) == 3

    # 1) Verify System One dynamically receives starry_eyes & Spin
    await _configure_systemone_decision_role("wasat-decision")
    captured_body: dict[str, Any] = {}
    with respx.mock(assert_all_called=False) as router:
        def _handler(request: httpx.Request) -> httpx.Response:
            captured_body.update(json.loads(request.content.decode("utf-8")))
            return httpx.Response(
                200,
                json={
                    "answers": {
                        "expression": {"choice": "starry_eyes", "probability": 0.94},
                        "motion": {"choice": "Spin", "probability": 0.89},
                        "outer_particle": {"choice": "sparkle", "probability": 0.91},
                        "fx_ParamFxSweatSingle": {"noul": 0.12},
                    }
                },
            )

        router.post("https://mock-decision.local/v1/systemone").mock(side_effect=_handler)
        async with get_db_connection() as db:
            cue = await decide_avatar_cue(db, user_text="今天要去吃大餐！", assistant_reply="太期待了！")
    assert cue is not None
    assert cue.source == "systemone"
    assert cue.expression == "starry_eyes"
    assert cue.motion == "Spin"
    assert cue.outer_particle == "sparkle"
    assert "starry_eyes" in captured_body["questions"]["expression"]["criteria"]
    assert "Spin" in captured_body["questions"]["motion"]["criteria"]

    # 2) Verify Chat JSON prompt includes starry_eyes & Spin, and filters out hallucinations
    hallucinating_mock = _StaticMockLLM(
        '{"expression":"laser_beam","motion":"Backflip","fx":{"ParamFxFake":0.95},"outer_particle":"fireworks"}'
    )
    set_role_llm_client_override("decision", hallucinating_mock)
    async with get_db_connection() as db:
        cue2 = await decide_avatar_cue(db, user_text="測試幻覺", assistant_reply="隨便回一下")
    assert cue2 is not None
    assert cue2.source == "chat_json"
    assert cue2.expression is None
    assert cue2.motion is None
    assert cue2.fx == {}
    assert cue2.outer_particle == "none"
    sys_prompt = hallucinating_mock.seen_messages[0][0]["content"]
    assert "starry_eyes" in sys_prompt
    assert "Spin" in sys_prompt


@pytest.mark.asyncio
async def test_systemone_protocol_and_http_400_fail_open() -> None:
    """System One returns exact expression/motion/FX without calling chat/completions, and 400 fails open."""
    await _configure_systemone_decision_role("wasat-decision")

    with respx.mock(assert_all_called=False) as router:
        sys_route = router.post("https://mock-decision.local/v1/systemone").mock(
            return_value=httpx.Response(
                200,
                json={
                    "answers": {
                        "expression": {"choice": "tsundere", "probability": 0.93},
                        "motion": {"choice": "TurnAway", "probability": 0.88},
                        "outer_particle": {"choice": "none", "probability": 0.9},
                        "fx_ParamFxSweatSingle": {"noul": 0.86},
                        "fx_ParamFxAngerVein": {"noul": 0.25},
                    }
                },
            )
        )
        chat_route = router.post("https://mock-decision.local/v1/chat/completions").mock(
            return_value=httpx.Response(500)
        )
        async with get_db_connection() as db:
            cue = await decide_avatar_cue(db, user_text="你很關心我嘛", assistant_reply="哼、才不是擔心你呢！")

    assert sys_route.call_count == 1
    assert chat_route.call_count == 0
    assert cue is not None
    assert cue.source == "systemone"
    assert cue.expression == "tsundere"
    assert cue.motion == "TurnAway"
    assert cue.fx == {"ParamFxSweatSingle": 0.86}
    assert any(t.gate == "avatar_director" and not t.fallback for t in get_recent_traces())

    # HTTP 400 on System One -> seamless Fail-Open to heuristic
    with respx.mock(assert_all_called=False) as router:
        router.post("https://mock-decision.local/v1/systemone").mock(
            return_value=httpx.Response(400, json={"error": "choice unsupported"})
        )
        async with get_db_connection() as db:
            fb_cue = await decide_avatar_cue(db, user_text="你關心我喔", assistant_reply="哼、才不是為了你呢")
    assert fb_cue is not None
    assert fb_cue.source == "heuristic"
    assert fb_cue.expression == "tsundere"
    assert any(t.gate == "avatar_director" and t.fallback for t in get_recent_traces())


@pytest.mark.asyncio
async def test_chat_json_think_strip_and_zero_cost_heuristics() -> None:
    """Chat JSON strips <think>/fences; unconfigured decision role runs zero-cost Chinese heuristics."""
    await init_db()
    mock_dec = _StaticMockLLM(
        "<think>選得意壞笑配眨眼</think>\n```json\n"
        '{"expression":"smug","motion":"Wink","fx":{"ParamFxSweatSingle":0.6},"outer_particle":"sparkle","hold_ms":5200,"confidence":0.91}\n'
        "```"
    )
    set_role_llm_client_override("decision", mock_dec)
    async with get_db_connection() as db:
        cue = await decide_avatar_cue(db, user_text="你好厲害", assistant_reply="那是當然的！")
    assert cue is not None
    assert cue.source == "chat_json"
    assert cue.expression == "smug"
    assert cue.motion == "Wink"
    assert cue.fx == {"ParamFxSweatSingle": 0.6}
    assert cue.outer_particle == "sparkle"
    assert cue.hold_ms == 5200

    # Clear override -> zero-cost heuristic track
    set_role_llm_client_override("decision", None)
    async with get_db_connection() as db:
        c_tsun = await decide_avatar_cue(db, user_text="謝謝你", assistant_reply="哼、才不是擔心你呢！")
        c_done = await decide_avatar_cue(
            db, user_text="幫我記午餐", assistant_reply="已建立待確認草稿卡片", tool_names_used=["propose_transaction"]
        )
        c_err = await decide_avatar_cue(db, user_text="記帳", assistant_reply="連線失敗", had_error=True)
        proactive_mood = await resolve_proactive_avatar_mood(db, "喝水提醒", "哼、才不是怕你渴到呢！")

    assert c_tsun is not None and c_tsun.source == "heuristic" and c_tsun.expression == "tsundere"
    assert c_done is not None and c_done.expression in ("laugh", "smile") and c_done.outer_particle == "sparkle"
    assert c_err is not None and c_err.expression in ("surprised", "panic") and c_err.motion == "Flinch"
    assert proactive_mood == "tsundere"


@pytest.mark.asyncio
async def test_sse_stream_emits_avatar_cue_and_respects_toggle() -> None:
    """POST /api/v1/agent/chat emits text_delta -> avatar_cue -> done, and skips avatar_cue when disabled."""
    await init_db()
    set_llm_client_override(_StaticMockLLM("哼、才不是為了幫你記帳呢！"))
    app = create_app()
    transport = httpx.ASGITransport(app=app)

    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        res = await client.post("/api/v1/agent/chat", json={"message": "早安", "stream": True})
        assert res.status_code == 200
        events: list[tuple[str, dict[str, Any]]] = []
        for block in res.text.strip().split("\n\n"):
            lines = [ln.strip() for ln in block.split("\n") if ln.strip()]
            if len(lines) >= 2 and lines[0].startswith("event:") and lines[1].startswith("data:"):
                events.append((lines[0][6:].strip(), json.loads(lines[1][5:].strip())))

        ev_names = [name for name, _ in events]
        assert "text_delta" in ev_names
        assert "avatar_cue" in ev_names
        assert "done" in ev_names
        assert ev_names.index("text_delta") < ev_names.index("avatar_cue") < ev_names.index("done")
        cue_ev = dict(events)["avatar_cue"]
        assert cue_ev["expression"] == "tsundere"
        assert dict(events)["done"]["avatar_cue"]["expression"] == "tsundere"

        # Toggle Gate 4 OFF
        cfg_res = await client.put("/api/v1/decision/config", json={"avatar_director_enabled": False})
        assert cfg_res.status_code == 200
        assert cfg_res.json()["avatar_director_enabled"] is False

        res2 = await client.post("/api/v1/agent/chat", json={"message": "再測試一次", "stream": True})
        assert res2.status_code == 200
        assert "event: avatar_cue" not in res2.text
        done_lines = [b for b in res2.text.strip().split("\n\n") if b.startswith("event: done")]
        assert len(done_lines) == 1
        done_data = json.loads(done_lines[0].split("\n")[1][5:].strip())
        assert "avatar_cue" not in done_data
