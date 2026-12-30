"""EventBus feedback loop listeners settling positive/negative reactions for shared topics."""

from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta

from app.core.database import get_db_connection
from app.core.events import (
    EventBus,
    NotificationAckedEvent,
    UserRepliedEvent,
    event_bus,
)
from app.web_radar.interests import settle_shared_topic_feedback

logger = logging.getLogger("proactive.interest_feedback")
REPLY_FEEDBACK_WINDOW_HOURS = 2


async def _on_notification_acked(event: NotificationAckedEvent) -> None:
    """Settle shared_topic feedback when user marks a proactive share notification done/dismissed/expired."""
    try:
        async with get_db_connection() as db:
            row = await (
                await db.execute(
                    "SELECT id FROM shared_topics WHERE notification_id = ? AND feedback_settled = 0 LIMIT 1",
                    (event.notification_id,),
                )
            ).fetchone()
            if not row:
                return
            if event.status == "done":
                await settle_shared_topic_feedback(db, shared_topic_id=int(row["id"]), positive=True)
            elif event.status in ("dismissed", "expired"):
                await settle_shared_topic_feedback(db, shared_topic_id=int(row["id"]), positive=False)
    except Exception as exc:  # noqa: BLE001 — never disrupt notification flow
        logger.debug("Interest share notification feedback settlement failed: %s", exc)


async def _on_user_replied(event: UserRepliedEvent) -> None:
    """Settle the most recent unsettled shared topic within 2h as positive when user replies."""
    try:
        ref_utc = datetime.fromtimestamp(event.timestamp, tz=UTC) if event.timestamp else datetime.now(UTC)
        now_iso = ref_utc.strftime("%Y-%m-%dT%H:%M:%SZ")
        cutoff_iso = (ref_utc - timedelta(hours=REPLY_FEEDBACK_WINDOW_HOURS)).strftime("%Y-%m-%dT%H:%M:%SZ")
        async with get_db_connection() as db:
            row = await (
                await db.execute(
                    """
                    SELECT id FROM shared_topics
                    WHERE feedback_settled = 0 AND shared_at >= ? AND shared_at <= ?
                    ORDER BY shared_at DESC, id DESC
                    LIMIT 1
                    """,
                    (cutoff_iso, now_iso),
                )
            ).fetchone()
            if row:
                await settle_shared_topic_feedback(
                    db, shared_topic_id=int(row["id"]), positive=True, now_utc=ref_utc
                )
    except Exception as exc:  # noqa: BLE001 — never disrupt chat flow
        logger.debug("Interest share user-reply feedback settlement failed: %s", exc)


def bind_interest_feedback_events(bus: EventBus | None = None) -> None:
    """Subscribe shared-topic feedback settlement handlers to EventBus."""
    target = bus or event_bus
    target.subscribe(NotificationAckedEvent, _on_notification_acked)
    target.subscribe(UserRepliedEvent, _on_user_replied)
