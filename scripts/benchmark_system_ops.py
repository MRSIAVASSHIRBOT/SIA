#!/usr/bin/env python3
"""Measure SIA's existing Windows system-operation baseline without Rust.

This script performs only read-only system queries and file operations inside
an automatically cleaned temporary directory. It does not make network
requests or print process IDs, process names, credentials, or file contents.
"""
from __future__ import annotations

import argparse
import json
import platform
import statistics
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from el_agent import diagnostics, operations  # noqa: E402
import psutil  # noqa: E402


def percentile(values: list[float], percentile_value: float) -> float:
    if not values:
        raise ValueError("percentile requires at least one sample")
    if not 0 <= percentile_value <= 100:
        raise ValueError("percentile must be between 0 and 100")
    ordered = sorted(values)
    index = max(
        0,
        min(
            len(ordered) - 1,
            int((percentile_value / 100) * len(ordered) + 0.999999) - 1,
        ),
    )
    return ordered[index]


def measure(
    name: str,
    operation: Callable[[], Any],
    summarize: Callable[[Any], dict[str, Any]],
    warmups: int,
    iterations: int,
) -> dict[str, Any]:
    for _ in range(warmups):
        operation()

    process = psutil.Process()
    cpu_before = process.cpu_times()
    rss_before = process.memory_info().rss
    samples_ms: list[float] = []
    last_result: Any = None

    for _ in range(iterations):
        started = time.perf_counter_ns()
        last_result = operation()
        samples_ms.append((time.perf_counter_ns() - started) / 1_000_000)

    cpu_after = process.cpu_times()
    rss_after = process.memory_info().rss
    cpu_delta_ms = (
        (cpu_after.user - cpu_before.user) + (cpu_after.system - cpu_before.system)
    ) * 1000

    return {
        "name": name,
        "iterations": iterations,
        "p50_ms": round(statistics.median(samples_ms), 3),
        "p95_ms": round(percentile(samples_ms, 95), 3),
        "mean_ms": round(statistics.mean(samples_ms), 3),
        "process_cpu_time_ms_total": round(cpu_delta_ms, 3),
        "rss_before_bytes": int(rss_before),
        "rss_after_bytes": int(rss_after),
        "rss_delta_bytes": int(rss_after - rss_before),
        "sample_ms": [round(value, 3) for value in samples_ms],
        "result_summary": summarize(last_result),
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--warmups", type=int, default=10,
        help="Warm-up calls per workload (default: 10)",
    )
    parser.add_argument(
        "--iterations", type=int, default=30,
        help="Measured calls per workload (default: 30)",
    )
    args = parser.parse_args()
    if not 1 <= args.warmups <= 50:
        parser.error("--warmups must be between 1 and 50")
    if not 5 <= args.iterations <= 200:
        parser.error("--iterations must be between 5 and 200")
    return args


def main() -> int:
    args = parse_args()
    results: list[dict[str, Any]] = []
    prefix = "SIA baseline benchmark\n"
    small_text = prefix + ("x" * (4096 - len(prefix.encode("utf-8"))))

    with tempfile.TemporaryDirectory(prefix="sia-rust-baseline-") as temporary:
        workspace = Path(temporary) / "workspace"
        operations.write_text_file(workspace, "seed.txt", small_text)

        workloads: list[
            tuple[str, Callable[[], Any], Callable[[Any], dict[str, Any]]]
        ] = [
            (
                "system_status",
                diagnostics.get_system_status,
                lambda value: {
                    "logical_cpu_count": value["platform"]["logical_cpu_count"],
                    "process_count": value["process_count"],
                },
            ),
            (
                "current_user_process_inventory",
                lambda: operations.list_user_processes(limit=20),
                lambda value: {"visible_process_count": len(value)},
            ),
            (
                "workspace_list",
                lambda: operations.list_workspace(workspace, limit=100),
                lambda value: {"entry_count": len(value)},
            ),
            (
                "workspace_read_4kib",
                lambda: operations.read_text_file(workspace, "seed.txt"),
                lambda value: {"bytes_read": value["size_bytes"]},
            ),
            (
                "workspace_write_4kib",
                lambda: operations.write_text_file(workspace, "output.txt", small_text),
                lambda value: {"bytes_written": value["written_bytes"]},
            ),
        ]

        for name, operation, summarize in workloads:
            results.append(
                measure(name, operation, summarize, args.warmups, args.iterations)
            )

    report = {
        "schema_version": 1,
        "kind": "sia-python-system-operations-baseline",
        "environment": {
            "os": platform.system(),
            "os_release": platform.release(),
            "architecture": platform.machine(),
            "python": platform.python_version(),
        },
        "warmups_per_workload": args.warmups,
        "iterations_per_workload": args.iterations,
        "network_requests_made": 0,
        "user_files_modified": False,
        "measurement_notes": {
            "process_cpu_time_ms_total": "Aggregate process CPU time across measured iterations.",
            "rss_before_after": "RSS snapshots before and after; this is not peak-memory profiling.",
            "sample_ms": "Per-iteration wall-clock samples in milliseconds.",
        },
        "workloads": results,
        "interpretation": (
            "Python baseline only; this is not a Rust comparison. Run on the target "
            "Windows device. Compare equivalent implementations with the same "
            "device, inputs and background load."
        ),
    }
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
