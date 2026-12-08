
"""Thin adapter layer for network calls – keeps the core pure."""

from __future__ import annotations
from typing import Any, Callable, Dict, Optional, Tuple

from . import health

PROBE_PROMPT = "ping"


def probe_lane(
    endpoint: str,
    model: str,
    timeout_ms: int = 5000,
    transport: Optional[Callable[[str, str, str, int], Tuple[Optional[int], str, int]]] = None,
) -> Dict[str, Any]:
    """
    Perform a probe using the supplied transport.

    If transport is None, a stub result indicating "down" is returned.
    """
    if transport is None:
        return {
            "status": "down",
            "reason": "no transport configured (stub)",
            "latency_ms": None,
            "http_status": None,
        }

    http_status, body, elapsed_ms = transport(endpoint, model, PROBE_PROMPT, timeout_ms)
    classification = health.classify_probe(
        http_status, body, elapsed_ms, timeout_ms
    )
    return {
        "status": classification["status"],
        "reason": classification["reason"],
        "latency_ms": elapsed_ms,
        "http_status": http_status,
    }


def fetch_balance(
    endpoint: str,
    transport: Optional[Callable[[str], Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """
    Retrieve balance information via the supplied transport.

    If transport is None, returns an empty stub.
    """
    if transport is None:
        return {"remaining": None, "unit": "tokens", "raw": {}}
    payload = transport(endpoint)
    return health.parse_balance(payload)
