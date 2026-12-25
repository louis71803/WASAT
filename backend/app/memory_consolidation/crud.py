"""Manual CRUD for Layer-4 people_entities and Layer-5 relationship_policies (forced user_explicit)."""

import json

import aiosqlite

from app.agent.persona import resolve_active_persona_id
from app.memory_consolidation.schemas import (
    PersonCreateRequest,
    PersonEntityItem,
    PersonUpdateRequest,
    PolicyCreateRequest,
    PolicyUpdateRequest,
    RelationshipPolicyItem,
)

VALID_POLICY_CATEGORIES = {"banter", "warmth", "style", "boundary"}


def _row_to_person(r: aiosqlite.Row) -> PersonEntityItem:
    try:
        aliases = json.loads(str(r["aliases_json"] or "[]"))
        if not isinstance(aliases, list):
            aliases = []
    except (json.JSONDecodeError, TypeError):
        aliases = []
    return PersonEntityItem(
        id=int(r["id"]),
        name=str(r["name"]),
        aliases=[str(a) for a in aliases],
        relationship=str(r["relationship"] or ""),
        summary=str(r["summary"] or ""),
        notes=str(r["notes"] or ""),
        source=str(r["source"] or "auto_inferred"),
        updated_at=str(r["updated_at"]),
    )


def _row_to_policy(r: aiosqlite.Row) -> RelationshipPolicyItem:
    d = dict(r)
    return RelationshipPolicyItem(
        id=int(d["id"]),
        persona_id=int(d["persona_id"]) if d.get("persona_id") is not None else 1,
        policy_key=str(d["policy_key"]),
        category=str(d["category"] or "style"),
        instruction=str(d["instruction"]),
        source=str(d["source"] or "auto_inferred"),
        confidence=float(d["confidence"]) if d["confidence"] is not None else 0.7,
        active=bool(d["active"]),
        updated_at=str(d["updated_at"]),
    )


async def list_people(db: aiosqlite.Connection) -> list[PersonEntityItem]:
    """List all Layer-4 people entities ordered by explicit priority then recency."""
    rows = await (
        await db.execute(
            "SELECT * FROM people_entities "
            "ORDER BY CASE WHEN source = 'user_explicit' THEN 0 ELSE 1 END, updated_at DESC, id DESC LIMIT 100"
        )
    ).fetchall()
    return [_row_to_person(r) for r in rows]


async def create_person(db: aiosqlite.Connection, payload: PersonCreateRequest) -> PersonEntityItem:
    """Manually create a person entity (forced source='user_explicit')."""
    name = payload.name.strip()[:80]
    if not name:
        raise ValueError("Person name must not be empty.")
    aliases = [a.strip()[:40] for a in payload.aliases if a.strip()][:6]
    try:
        cur = await db.execute(
            """
            INSERT INTO people_entities (name, aliases_json, relationship, summary, notes, source, updated_at)
            VALUES (?, ?, ?, ?, ?, 'user_explicit', datetime('now'))
            """,
            (name, json.dumps(aliases, ensure_ascii=False), payload.relationship.strip()[:80],
             payload.summary.strip()[:300], payload.notes.strip()[:500]),
        )
        await db.commit()
    except aiosqlite.IntegrityError as exc:
        raise ValueError(f"Person '{name}' already exists.") from exc
    row = await (await db.execute("SELECT * FROM people_entities WHERE id = ?", (cur.lastrowid,))).fetchone()
    assert row is not None
    return _row_to_person(row)


async def update_person(
    db: aiosqlite.Connection, person_id: int, payload: PersonUpdateRequest
) -> PersonEntityItem | None:
    """Manually edit a person entity (forced source='user_explicit' to protect from dreaming)."""
    existing = await (await db.execute("SELECT * FROM people_entities WHERE id = ?", (person_id,))).fetchone()
    if not existing:
        return None
    new_name = payload.name.strip()[:80] if payload.name is not None else str(existing["name"])
    if not new_name:
        raise ValueError("Person name must not be empty.")
    aliases_json = (
        json.dumps([a.strip()[:40] for a in payload.aliases if a.strip()][:6], ensure_ascii=False)
        if payload.aliases is not None
        else str(existing["aliases_json"] or "[]")
    )
    new_rel = payload.relationship.strip()[:80] if payload.relationship is not None else str(existing["relationship"] or "")
    new_sum = payload.summary.strip()[:300] if payload.summary is not None else str(existing["summary"] or "")
    new_notes = payload.notes.strip()[:500] if payload.notes is not None else str(existing["notes"] or "")
    try:
        await db.execute(
            """
            UPDATE people_entities
            SET name = ?, aliases_json = ?, relationship = ?, summary = ?, notes = ?,
                source = 'user_explicit', updated_at = datetime('now')
            WHERE id = ?
            """,
            (new_name, aliases_json, new_rel, new_sum, new_notes, person_id),
        )
        await db.commit()
    except aiosqlite.IntegrityError as exc:
        raise ValueError(f"Person '{new_name}' already exists.") from exc
    row = await (await db.execute("SELECT * FROM people_entities WHERE id = ?", (person_id,))).fetchone()
    return _row_to_person(row) if row else None


async def delete_person(db: aiosqlite.Connection, person_id: int) -> bool:
    """Delete a person entity by ID."""
    cur = await db.execute("DELETE FROM people_entities WHERE id = ?", (person_id,))
    await db.commit()
    return (cur.rowcount or 0) > 0


async def list_policies(
    db: aiosqlite.Connection,
    *,
    persona_id: int | None = None,
) -> list[RelationshipPolicyItem]:
    """List Layer-5 relationship policies for the active (or specified) persona."""
    target_pid = persona_id if persona_id is not None else await resolve_active_persona_id(db)
    rows = await (
        await db.execute(
            "SELECT * FROM relationship_policies "
            "WHERE persona_id = ? "
            "ORDER BY active DESC, CASE WHEN source = 'user_explicit' THEN 0 ELSE 1 END, "
            "confidence DESC, updated_at DESC, id DESC LIMIT 100",
            (target_pid,),
        )
    ).fetchall()
    return [_row_to_policy(r) for r in rows]


async def create_policy(db: aiosqlite.Connection, payload: PolicyCreateRequest) -> RelationshipPolicyItem:
    """Manually create a persona-scoped relationship policy (forced source='user_explicit', confidence=1.0)."""
    policy_key = payload.policy_key.strip()[:80]
    instruction = payload.instruction.strip()[:300]
    if not policy_key or not instruction:
        raise ValueError("policy_key and instruction must not be empty.")
    category = payload.category if payload.category in VALID_POLICY_CATEGORIES else "style"
    target_pid = payload.persona_id if payload.persona_id is not None else await resolve_active_persona_id(db)
    try:
        cur = await db.execute(
            """
            INSERT INTO relationship_policies (
                persona_id, policy_key, category, instruction, source, confidence, active, updated_at
            )
            VALUES (?, ?, ?, ?, 'user_explicit', 1.0, ?, datetime('now'))
            """,
            (target_pid, policy_key, category, instruction, 1 if payload.active else 0),
        )
        await db.commit()
    except aiosqlite.IntegrityError as exc:
        raise ValueError(f"Policy key '{policy_key}' already exists for this persona.") from exc
    row = await (await db.execute("SELECT * FROM relationship_policies WHERE id = ?", (cur.lastrowid,))).fetchone()
    assert row is not None
    return _row_to_policy(row)


async def update_policy(
    db: aiosqlite.Connection, policy_id: int, payload: PolicyUpdateRequest
) -> RelationshipPolicyItem | None:
    """Manually edit or toggle a relationship policy (preserving source when only toggling active)."""
    existing = await (await db.execute("SELECT * FROM relationship_policies WHERE id = ?", (policy_id,))).fetchone()
    if not existing:
        return None
    old_cat = str(existing["category"] or "style")
    old_instr = str(existing["instruction"])
    old_source = str(existing["source"] or "auto_inferred")
    old_conf = float(existing["confidence"]) if existing["confidence"] is not None else 0.7
    new_cat = payload.category if payload.category is not None else old_cat
    if new_cat not in VALID_POLICY_CATEGORIES:
        new_cat = "style"
    new_instr = payload.instruction.strip()[:300] if payload.instruction is not None else old_instr
    if not new_instr:
        raise ValueError("Policy instruction must not be empty.")
    new_active = int(payload.active) if payload.active is not None else int(existing["active"])
    content_changed = (payload.instruction is not None and new_instr != old_instr) or (
        payload.category is not None and new_cat != old_cat
    )
    new_source = "user_explicit" if (content_changed or old_source == "user_explicit") else old_source
    new_conf = 1.0 if new_source == "user_explicit" else old_conf
    await db.execute(
        """
        UPDATE relationship_policies
        SET category = ?, instruction = ?, active = ?,
            source = ?, confidence = ?, updated_at = datetime('now')
        WHERE id = ?
        """,
        (new_cat, new_instr, new_active, new_source, new_conf, policy_id),
    )
    await db.commit()
    row = await (await db.execute("SELECT * FROM relationship_policies WHERE id = ?", (policy_id,))).fetchone()
    return _row_to_policy(row) if row else None


async def delete_policy(db: aiosqlite.Connection, policy_id: int) -> bool:
    """Delete a relationship policy by ID."""
    cur = await db.execute("DELETE FROM relationship_policies WHERE id = ?", (policy_id,))
    await db.commit()
    return (cur.rowcount or 0) > 0
