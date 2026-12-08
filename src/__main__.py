
"""Command‑line entry point."""

import argparse
import sys
import time
from pathlib import Path
from typing import Any, Dict, List

from . import health, probe

# ---------------------------------------------------------------------------


def _load_simple_yaml(path: Path) -> Dict[str, Any]:
    """
    Very small subset parser: ignores comments, supports top‑level keys and a
    list of lane dictionaries using an indented ``-`` syntax.
    """
    data: Dict[str, Any] = {}
    lanes: List[Dict[str, Any]] = []
    current_lane: Dict[str, Any] = {}
    in_lanes = False

    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.split("#", 1)[0].strip()
        if not line:
            continue
        if line.startswith("lanes:"):
            in_lanes = True
            continue
        if in_lanes:
            if line.startswith("-"):
                if current_lane:
                    lanes.append(current_lane)
                current_lane = {}
                line = line[1:].strip()
                if not line:
                    continue
            if ":" in line:
                key, val = line.split(":", 1)
                current_lane[key.strip()] = _parse_scalar(val.strip())
        else:
            if ":" in line:
                key, val = line.split(":", 1)
                data[key.strip()] = _parse_scalar(val.strip())
    if current_lane:
        lanes.append(current_lane)
    data["lanes"] = lanes
    return data


def _parse_scalar(value: str) -> Any:
    """Very tiny scalar parser – tries int, then float, else returns string."""
    if not value:
        return ""
    try:
        return int(value)
    except ValueError:
        try:
            return float(value)
        except ValueError:
            return value


def _demo_output(config: Dict[str, Any]) -> None:
    """Print a static demonstration using the lane list from the config."""
    lanes = config.get("lanes", [])
    demo_results = []
    for lane in lanes:
        # Fake some data: first lane up, second degraded, rest down
        idx = lanes.index(lane)
        if idx == 0:
            status = "up"
            latency = 123
        elif idx == 1:
            status = "degraded"
            latency = None
        else:
            status = "down"
            latency = None
        demo_results.append(
            {
                "name": lane.get("name", f"lane-{idx}"),
                "status": status,
                "latency_ms": latency,
                "last_429_epoch": None,
            }
        )
    for r in demo_results:
        print(health.lane_status_line(r))
    print("\nSummary:")
    summary = health.summarize_lanes(demo_results)
    for k, v in summary.items():
        print(f"  {k}: {v}")


def _live_probe(config: Dict[str, Any]) -> None:
    """Perform a real (but still stubbed) probe if a transport is supplied."""
    # In this open‑source example we do not provide a real transport.
    # The user is expected to inject one in their own code.
    print("Live mode requested but no transport is configured. Exiting.")
    sys.exit(0)


def main(argv: List[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description="Model lane health probe – read‑only status aggregation."
    )
    parser.add_argument(
        "--config",
        default="config.example.yaml",
        help="Path to a YAML configuration file (default: config.example.yaml)",
    )
    parser.add_argument(
        "--probe",
        action="store_true",
        help="Run a demo probe without any real network traffic.",
    )
    parser.add_argument(
        "--live",
        action="store_true",
        help="Perform live probes (requires a transport implementation).",
    )
    args = parser.parse_args(argv)

    config_path = Path(args.config)
    if not config_path.is_file():
        print(f"Config file not found: {config_path}", file=sys.stderr)
        sys.exit(1)

    config = _load_simple_yaml(config_path)

    if args.probe:
        _demo_output(config)
        sys.exit(0)

    if args.live:
        _live_probe(config)
        sys.exit(0)

    # No flags – show help
    parser.print_help()
    sys.exit(0)


if __name__ == "__main__":
    main()
