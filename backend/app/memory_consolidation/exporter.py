"""Markdown backup exporter for W.A.S.A.T. five-layer memory (grouped cleanly per persona)."""

import aiosqlite

from app.agent.memory import list_profile_facts
from app.agent.persona import ensure_default_persona, get_local_now
from app.memory_consolidation.crud import list_people, list_policies
from app.memory_consolidation.overview import load_consolidation_config
from app.memory_consolidation.schemas import MemoryExportResponse


async def export_memory_markdown(
    db: aiosqlite.Connection,
    *,
    persona_id: int | None = None,
) -> MemoryExportResponse:
    """Assemble a clean Markdown memory backup without leaking any forgotten topics."""
    await ensure_default_persona(db)
    cfg = await load_consolidation_config(db)
    local_now, tz_label = get_local_now(str(cfg["timezone"]))
    date_str = local_now.date().isoformat()
    filename = f"wasat-memory-{date_str}.md"

    if persona_id is not None:
        persona_rows = list(
            await (
                await db.execute("SELECT id, name, content_md, is_active FROM personas WHERE id = ?", (persona_id,))
            ).fetchall()
        )
    else:
        persona_rows = list(
            await (
                await db.execute("SELECT id, name, content_md, is_active FROM personas ORDER BY is_active DESC, id ASC")
            ).fetchall()
        )

    facts = await list_profile_facts(db)
    brief_row = await (
        await db.execute("SELECT brief_md, created_at FROM memory_briefs ORDER BY id DESC LIMIT 1")
    ).fetchone()
    people = await list_people(db)
    tomb_row = await (await db.execute("SELECT COUNT(*) AS cnt FROM forgotten_tombstones")).fetchone()
    tombstone_count = int(tomb_row["cnt"]) if tomb_row else 0

    lines: list[str] = [
        f"# W.A.S.A.T. Memory Backup ({date_str})",
        "",
        f"> Exported at: {local_now.isoformat(timespec='seconds')} ({tz_label})",
        "",
        "## SOUL (Personas)",
        "",
    ]

    if persona_rows:
        for p in persona_rows:
            active_tag = " [active]" if bool(p["is_active"]) else ""
            lines.append(f"### {p['name']}{active_tag}")
            lines.append("")
            lines.append(str(p["content_md"] or "").strip() or "_(No persona content)_")
            lines.append("")
    else:
        lines.extend(["_(No matching persona found)_", ""])

    lines.extend(["## USER & MEMORY (Active L1 Profile)", ""])
    if facts:
        for f in facts:
            tag = "manual" if f.source == "user_explicit" else "dreamed"
            lines.append(f"- **[{f.category}] {f.fact_key}**: {f.fact_value} _({tag})_")
    else:
        lines.append("_(No active L1 profile facts)_")

    lines.extend(["", "## RECENT BRIEF", ""])
    if brief_row and str(brief_row["brief_md"] or "").strip():
        lines.append(f"_Updated: {brief_row['created_at']}_")
        lines.append("")
        lines.append(str(brief_row["brief_md"]).strip())
    else:
        lines.append("_(No recent life brief yet)_")

    lines.extend(["", "## PEOPLE", ""])
    if people:
        for p in people:
            alias_str = f" (aliases: {', '.join(p.aliases)})" if p.aliases else ""
            rel_str = f" — {p.relationship}" if p.relationship else ""
            tag = "manual" if p.source == "user_explicit" else "dreamed"
            detail = f": {p.summary}" if p.summary else ""
            lines.append(f"- **{p.name}**{alias_str}{rel_str}{detail} _({tag})_")
    else:
        lines.append("_(No people profiles recorded)_")

    lines.extend(["", "## POLICIES (How to Treat You — Per Persona)", ""])
    if persona_rows:
        for p in persona_rows:
            pid = int(p["id"])
            pols = await list_policies(db, persona_id=pid)
            lines.append(f"### {p['name']}")
            if pols:
                for pol in pols:
                    state = "active" if pol.active else "paused"
                    tag = "manual" if pol.source == "user_explicit" else "dreamed"
                    lines.append(f"- **[{pol.category}] {pol.policy_key}** ({state}, {tag}): {pol.instruction}")
            else:
                lines.append("_(No relationship policies recorded)_")
            lines.append("")
    else:
        lines.append("_(No relationship policies recorded)_")

    lines.extend(
        [
            "## FORGET PROTECTION (Hash Tombstones)",
            "",
            f"- Active irreversible writeback-protection tombstones: **{tombstone_count}**",
            "- _(For privacy, tombstone hashes and forgotten topics are never exported.)_",
            "",
        ]
    )

    return MemoryExportResponse(filename=filename, markdown="\n".join(lines))
