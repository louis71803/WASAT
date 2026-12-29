"""Pydantic v2 schemas for Gate 4 Avatar Director and dynamic .iki capability registry."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

OuterParticleKind = Literal["none", "zzz", "music", "sparkle", "heart"]
AvatarCueSource = Literal["systemone", "chat_json", "heuristic", "fallback"]

VALID_OUTER_PARTICLES: tuple[OuterParticleKind, ...] = (
    "none",
    "zzz",
    "music",
    "sparkle",
    "heart",
)


class AvatarCapabilityItem(BaseModel):
    """Single expression, motion, or FX parameter descriptor synced from an active .iki pack."""

    id: str = Field(..., min_length=1, max_length=80)
    label: str = Field(default="", max_length=60)
    cue: str = Field(default="", max_length=200)
    default_motion: str | None = Field(default=None, max_length=60)


class AvatarCapabilitiesPayload(BaseModel):
    """Dynamic capability manifest describing what the active .iki avatar can perform."""

    pack_id: str = Field(default="default", max_length=120)
    pack_name: str = Field(default="", max_length=120)
    persona_style: str = Field(default="", max_length=400)
    disabled_motions: list[str] = Field(default_factory=list)
    expressions: list[AvatarCapabilityItem] = Field(default_factory=list)
    motions: list[AvatarCapabilityItem] = Field(default_factory=list)
    loops: list[str] = Field(default_factory=lambda: ["Idle", "Listening", "Thinking", "Swaying"])
    fx_params: list[AvatarCapabilityItem] = Field(default_factory=list)
    outer_particles: list[str] = Field(
        default_factory=lambda: ["none", "zzz", "music", "sparkle", "heart"]
    )


class AvatarCue(BaseModel):
    """Structured performance cue emitted after assistant reply to drive the 2.5D avatar."""

    expression: str | None = None
    motion: str | None = None
    loop: str | None = None
    fx: dict[str, float] = Field(default_factory=dict)
    outer_particle: OuterParticleKind = "none"
    hold_ms: int = Field(default=4500, ge=1200, le=12000)
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    source: AvatarCueSource = "heuristic"
    latency_ms: int = Field(default=0, ge=0)
