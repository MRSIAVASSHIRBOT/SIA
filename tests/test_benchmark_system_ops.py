from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "sia_benchmark_system_ops", ROOT / "scripts" / "benchmark_system_ops.py"
)
assert SPEC is not None and SPEC.loader is not None
benchmark = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(benchmark)


def test_percentile_uses_nearest_rank_for_small_samples() -> None:
    samples = [1.0, 2.0, 3.0, 4.0, 5.0]
    assert benchmark.percentile(samples, 0) == 1.0
    assert benchmark.percentile(samples, 50) == 3.0
    assert benchmark.percentile(samples, 95) == 5.0
    assert benchmark.percentile(samples, 100) == 5.0


def test_percentile_rejects_empty_samples_and_invalid_percentages() -> None:
    with pytest.raises(ValueError, match="at least one sample"):
        benchmark.percentile([], 95)
    with pytest.raises(ValueError, match="between 0 and 100"):
        benchmark.percentile([1.0], 101)


def test_measure_emits_only_the_supplied_safe_summary() -> None:
    calls = 0

    def operation() -> dict[str, str]:
        nonlocal calls
        calls += 1
        return {"private_value": "must-not-appear"}

    result = benchmark.measure(
        "test",
        operation,
        lambda _: {"safe_count": 1},
        warmups=2,
        iterations=5,
    )

    assert calls == 7
    assert result["iterations"] == 5
    assert result["result_summary"] == {"safe_count": 1}
    assert "private_value" not in repr(result)
    assert "must-not-appear" not in repr(result)


def test_main_emits_privacy_safe_read_only_json_report(monkeypatch, capsys) -> None:
    monkeypatch.setattr(sys, "argv", ["benchmark_system_ops.py", "--warmups", "1", "--iterations", "5"])

    assert benchmark.main() == 0
    report = json.loads(capsys.readouterr().out)

    assert report["kind"] == "sia-python-system-operations-baseline"
    assert report["network_requests_made"] == 0
    assert report["user_files_modified"] is False
    assert report["warmups_per_workload"] == 1
    assert report["iterations_per_workload"] == 5
    assert report["measurement_notes"]["rss_before_after"].endswith("not peak-memory profiling.")
    assert {item["name"] for item in report["workloads"]} == {
        "system_status",
        "current_user_process_inventory",
        "workspace_list",
        "workspace_read_4kib",
        "workspace_write_4kib",
    }
    serialized = json.dumps(report).lower()
    for forbidden in ("private_value", "password", "access_token", "process_name", "command_line"):
        assert forbidden not in serialized
