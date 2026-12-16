"""Shared process-level async locks to prevent cross-module write races without circular imports."""

import asyncio

# Shared between memory_consolidation.dreamer (L4 writeback) and agent.forget_service (safe forget).
CONSOLIDATION_LOCK = asyncio.Lock()
