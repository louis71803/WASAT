"""History message sanitization helpers extracted from agent/history.py."""

from typing import Any


def sanitize_tool_call_sequence(raw_history: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Ensure every assistant tool_calls turn has complete matching tool responses and no orphan tools."""
    sanitized: list[dict[str, Any]] = []
    idx = 0
    total = len(raw_history)
    while idx < total:
        msg = raw_history[idx]
        role = msg.get("role")
        if role == "tool":
            idx += 1
            continue
        if role == "assistant" and msg.get("tool_calls"):
            raw_tcs = msg["tool_calls"]
            expected_ids = [
                str(tc.get("id")) for tc in raw_tcs if isinstance(tc, dict) and tc.get("id")
            ]
            j = idx + 1
            matched_tools: list[dict[str, Any]] = []
            seen_ids: set[str] = set()
            while j < total and raw_history[j].get("role") == "tool":
                t_msg = raw_history[j]
                tc_id = str(t_msg.get("tool_call_id") or "")
                if tc_id in expected_ids and tc_id not in seen_ids:
                    matched_tools.append(t_msg)
                    seen_ids.add(tc_id)
                j += 1
            if expected_ids and all(eid in seen_ids for eid in expected_ids):
                sanitized.append(msg)
                sanitized.extend(matched_tools)
            else:
                fallback_text = str(msg.get("content") or "").strip()
                if fallback_text:
                    sanitized.append({"role": "assistant", "content": fallback_text})
            idx = j
            continue
        sanitized.append(msg)
        idx += 1
    return sanitized


__all__ = ["sanitize_tool_call_sequence"]
