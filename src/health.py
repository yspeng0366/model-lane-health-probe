
"""Pure‑function core for model‑lane health probing."""

from __future__ import annotations
from typing import Any, Dict, List, Optional


def classify_probe(
    status_code: Optional[int],
    body_text: str,
    elapsed_ms: int,
    timeout_ms: int,
) -> Dict[str, str]:
    """
    Classify a single probe result.

    Returns a dict with keys:
        - status: "up" | "degraded" | "down"
        - reason: human readable explanation
    """
    # timeout or missing status => down
    if status_code is None or elapsed_ms >= timeout_ms:
        return {"status": "down", "reason": "timeout or no status"}

    if status_code == 429:
        return {
            "status": "degraded",
            "reason": "received 429 – cooling down",
        }

    if status_code == 200 and body_text.strip():
        return {"status": "up", "reason": "OK"}

    # Any other 4xx / 5xx falls to down
    if 400 <= (status_code or 0) < 600:
        return {"status": "down", "reason": f"HTTP {status_code}"}

    # Fallback
    return {"status": "down", "reason": "unknown response"}


def next_retry_delay(
    failures: int,
    base_seconds: int = 20,
    max_seconds: int = 600,
) -> int:
    """
    Exponential back‑off delay in seconds.

    failures >= 1 → base * 2**(failures‑1) capped at max_seconds.
    failures <= 0 → 0
    """
    if failures <= 0:
        return 0
    delay = base_seconds * (2 ** (failures - 1))
    return min(delay, max_seconds)


def earliest_retry_epoch(
    last_429_epoch: Optional[int],
    failures: int,
    base_seconds: int = 20,
    max_seconds: int = 600,
    now_epoch: Optional[int] = None,
) -> int:
    """
    Compute the earliest epoch (seconds since Unix epoch) at which the next
    retry may be attempted.
    """
    if last_429_epoch is None:
        return 0
    delay = next_retry_delay(failures, base_seconds, max_seconds)
    return last_429_epoch + delay


def next_retry_at(
    last_429_epoch: Optional[int],
    base_seconds: int = 20,
    max_seconds: int = 600,
) -> int:
    """
    Convenience wrapper used by the CLI: assume a single failure (the most
    recent 429) and return the epoch for the next retry.
    """
    # Treat the most recent 429 as the first failure.
    return earliest_retry_epoch(last_429_epoch, failures=1, base_seconds=base_seconds, max_seconds=max_seconds)


def summarize_lanes(results: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Aggregate a list of lane probe dictionaries.

    Each lane dict must contain:
        name, status, latency_ms (int|None), last_429_epoch (int|None)
    """
    total = len(results)
    counts = {"up": 0, "degraded": 0, "down": 0}
    worst_latency: Optional[int] = None

    for lane in results:
        status = lane.get("status")
        if status in counts:
            counts[status] += 1
        latency = lane.get("latency_ms")
        if latency is not None:
            if worst_latency is None or latency > worst_latency:
                worst_latency = latency

    all_up = counts["up"] == total

    summary = {
        "total": total,
        "up": counts["up"],
        "degraded": counts["degraded"],
        "down": counts["down"],
        "worst_latency_ms": worst_latency,
        "all_up": all_up,
    }
    return summary


def lane_status_line(lane: Dict[str, Any]) -> str:
    """
    Human readable one‑line description of a lane.
    """
    name = lane.get("name", "<unknown>")
    status = lane.get("status", "unknown")
    latency = lane.get("latency_ms")
    latency_str = f"{latency}ms" if latency is not None else "n/a"
    return f"{name}: {status} ({latency_str})"


def is_cooling_down(
    last_429_epoch: Optional[int],
    failures: int,
    now_epoch: int,
) -> bool:
    """
    Return True if we are still inside the cooldown window.
    """
    if last_429_epoch is None:
        return False
    retry_epoch = earliest_retry_epoch(
        last_429_epoch, failures, now_epoch=now_epoch
    )
    return now_epoch < retry_epoch


def parse_balance(payload: Dict[str, Any]) -> Dict[str, Any]:
    """
    Extract remaining quota information from a balance endpoint payload.
    """
    remaining_keys = ["remaining", "balance", "quota_remaining"]
    remaining: Optional[float] = None
    for key in remaining_keys:
        if key in payload:
            try:
                remaining = float(payload[key])
            except (TypeError, ValueError):
                remaining = None
            break

    unit = payload.get("unit", "tokens")
    return {"remaining": remaining, "unit": unit, "raw": payload}
