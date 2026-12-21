"""Shared process-level async locks to prevent cross-module write races without circular imports."""

import asyncio
from collections import OrderedDict

# Shared between memory_consolidation.dreamer (L4 writeback) and agent.forget_service (safe forget).
CONSOLIDATION_LOCK = asyncio.Lock()

_CONV_LOCKS_MAX = 256
_CONVERSATION_LOCKS: OrderedDict[int, asyncio.Lock] = OrderedDict()


def get_conversation_lock(conversation_id: int) -> asyncio.Lock:
    """Return a per-conversation asyncio.Lock to serialize concurrent turns on the same thread."""
    cid = int(conversation_id)
    lock = _CONVERSATION_LOCKS.get(cid)
    if lock is not None:
        _CONVERSATION_LOCKS.move_to_end(cid)
        return lock
    lock = asyncio.Lock()
    _CONVERSATION_LOCKS[cid] = lock
    while len(_CONVERSATION_LOCKS) > _CONV_LOCKS_MAX:
        old_id, old_lock = next(iter(_CONVERSATION_LOCKS.items()))
        if old_lock.locked():
            break
        _CONVERSATION_LOCKS.pop(old_id, None)
    return lock
