# SIA Rust Pilot Audit

**Date:** 2026-12-28  
**Repository:** `MRSIAVASSHIRBOT/SIA`  
**Audited base:** `main` at `c3af84cc800f2ad6dc7d8161987e22e543171d68`  
**Status:** Static architecture/code review complete; production Rust pilot is **not approved yet**.  
**Change scope:** This audit document plus a local-only benchmark helper. No runtime, dependency, deployment, or security-policy changes.

## Executive decision

Do not rewrite SIA's Windows runtime or Android native inference layer in Rust solely to pursue a general speed-up. The inspected paths are primarily operating-system I/O, network I/O, orchestration, or inference delegated to existing native engines. No repository evidence currently identifies a CPU-bound Python hot path that would justify introducing a Rust binary or FFI boundary.

The next valid step is target-device profiling and a repeatable baseline. A Rust spike should be implemented only for a specific measured hot function, with equivalent behavior and security semantics.

## Current implementation observed

- **Windows:** Python 3.11+ package, FastAPI local API, CLI/desktop control center, scheduler, workspace operations, process inventory, diagnostics, provider routing and optional foreground voice.
- **Android:** Kotlin application and platform adapters. Optional offline model inference is already implemented through JNI/C++ and pinned `llama.cpp` / `whisper.cpp` dependencies.
- **Native inference:** `android/src/main/cpp/CMakeLists.txt` builds native Llama and Whisper JNI libraries. `native_llama.cpp` and `native_whisper.cpp` call the upstream native inference APIs directly.
- **Python packaging:** `pyproject.toml` currently packages the Python application and does not declare Rust, PyO3 or Maturin dependencies.
- **Quality gates:** CI includes Python tests/lint/dependency audit and separate Android and Windows packaging workflows. Passing CI is not physical-device performance evidence.

## Candidate-by-candidate assessment

| Area | Current path | Dominant work visible in source | Rust decision |
|---|---|---|---|
| Process inventory and close requests | `src/el_agent/operations.py` | `psutil` process enumeration, account/PID checks, Windows window enumeration and OS messages | Keep Python/psutil. These are OS/API-bound operations; Rust would still make substantially the same system calls. Preserve the existing identity checks and graceful-close-only policy. |
| Workspace file operations | `src/el_agent/operations.py` | Bounded UTF-8 filesystem reads/writes, path validation, symlink/reparse-point checks and atomic replacement | Keep Python. File-system latency and OS checks dominate; current code has explicit bounds and security tests. |
| System diagnostics | `src/el_agent/diagnostics.py` | Aggregate metrics collected through `psutil`; CPU sampling explicitly waits for a 0.1-second interval | Keep Python. Reimplementing the same sampling and OS metric calls in Rust does not remove the intentional sampling interval. |
| Worker supervision | `src/el_agent/runtime.py` | asyncio lifecycle management, bounded restart backoff, thread hand-off and cancellation handling | Keep Python. This is orchestration rather than compute-heavy work. |
| Local/cloud text providers and KHERADVAR client | `src/el_agent/providers.py`, `src/el_agent/hub.py` | HTTP requests, response parsing, credential-store access, timeouts and remote model/service latency | Keep Python. Network and remote-service time are expected to dominate; a Rust HTTP client would not make remote inference faster. |
| Windows speech | `src/el_agent/voice.py` | Python orchestration around optional SoundDevice/Vosk bindings and a local model | Do not rewrite without profiling recognition itself. The model/runtime, not orchestration syntax, is the likely dominant cost. |
| Android LLM/STT | `android/src/main/cpp/native_llama.cpp`, `native_whisper.cpp` | Native C++ inference over pinned upstream engines | Keep the current native path. It is already outside the Python interpreter; replacing a thin JNI/C++ bridge with Rust has no demonstrated performance case. |

## Rust adoption position for SIA

### Not justified now

- Replacing all Python modules with Rust.
- Replacing `psutil` calls with a new Rust process/system monitor without measurements.
- Introducing a continuously running Rust sidecar solely to increase throughput without a measured throughput bottleneck.
- Replacing the existing Android C++ inference wrappers with Rust.
- Adding PyO3/Maturin dependencies to the production package before a concrete module is selected.

### Potentially justified later

A small Rust module may be considered if profiling identifies a deterministic, CPU-bound function with meaningful user-visible cost. The preferred integration would be:

1. Keep the public Python API and typed input/output contract stable.
2. Implement only the hot function in a small Rust crate.
3. Expose it through PyO3/Maturin if an in-process Python extension is appropriate.
4. Keep a pure-Python fallback for platforms/builds where the extension is unavailable.
5. Avoid a separate local service unless process isolation or independent lifecycle is demonstrably necessary.

For Android, consider Rust only for a reusable, platform-neutral native component with a well-defined Kotlin boundary. Do not disturb Llama/Whisper inference without a separate correctness, ABI and performance case.

## Required baseline before any Rust implementation

Measurements must be taken on the actual target device(s), not inferred from a GitHub-hosted runner or a different operating system.

Record for each representative workload:

- Device/CPU, OS version, Python/Kotlin/NDK versions and build mode.
- Exact input size and workload description; never include credentials, file contents or private user data in benchmark output.
- Warm-up count and measured iteration count.
- Wall-clock p50 and p95 latency; throughput where applicable.
- Process CPU time and resident-memory snapshots (before/after); use a platform profiler for peak memory.
- Whether time is spent in Python code, OS calls, disk I/O, model inference, or remote network waits.

Suggested initial protocol: 10 warm-up runs followed by at least 30 measured runs per workload, with the same device, inputs, configuration and background-load conditions for both implementations. Report raw samples or a privacy-safe aggregate summary alongside p50/p95. Separate cold-start from warm-run results.

Use a Python profiler (for example `cProfile` or a sampling profiler) to identify Python CPU hotspots. For remote provider and KHERADVAR calls, separate client-side processing from network/service latency. For speech and local inference, measure model-load time and inference time separately.

## Proposed acceptance gate for a Rust spike

These are proposed engineering thresholds, not results from an executed benchmark:

- A measured CPU-bound function must account for a material share of the representative workload (suggested screening threshold: at least 15% of CPU time).
- The Rust implementation must preserve exact observable behavior, input bounds, authorization, privacy and error semantics.
- Adoption should require a repeatable improvement of at least 20% in p95 latency or throughput, or at least 25% lower CPU consumption, with no material memory regression.
- All existing tests plus Rust-specific parity, malformed-input, boundary and failure-path tests must pass.
- Build and release workflows must produce reproducible artifacts for each supported target.
- Any `unsafe` Rust must be narrowly scoped, justified and reviewed; safe Rust is the default.
- If the benefit does not clear the gate, keep the Python/native implementation and record the result.

## Security and compatibility invariants

Any future System Engine must preserve SIA's current boundaries:

- No arbitrary shell, script, command, executable path or caller-supplied URL execution.
- Preserve explicit owner confirmation for mutating or externally visible actions.
- Preserve process identity/account checks and graceful-close-only behavior.
- Preserve bounded request sizes, timeouts, file sizes and workspace confinement.
- Do not expose credentials, model payloads, process command lines or file contents in diagnostics/logs.
- Keep local operation independent from optional KHERADVAR/provider availability.
- Preserve unknown-outcome behavior; do not automatically replay ambiguous external actions.

## Recommended next execution step

Run `python scripts/benchmark_system_ops.py` from the repository root on the real Windows SIA installation. The helper measures the existing Python system-status, current-user process-inventory and bounded temporary-workspace operations; it performs no network requests and writes only inside an automatically cleaned temporary directory. It reports p50/p95 latency, per-workload process CPU time, resident-memory before/after snapshots and raw timing samples. This is a Python baseline only, not a Rust comparison.

Separately profile offline inference on a representative Android device, recording model-load and inference time independently. Profile full user-visible flows and select a Rust candidate only if a CPU profile shows a genuinely compute-bound hotspot. Until then, the technically correct SIA decision is **no production Rust migration**.



## Hosted-runner baseline results (2026-12-28)

The dedicated GitHub Actions workflow completed successfully and uploaded separate Linux and Windows reports. These results validate that the measurement helper ran and produced structured output; they are **not measurements from the owner's computer**.

| Workload | Windows p50 | Windows p95 | Linux p50 | Linux p95 |
|---|---:|---:|---:|---:|
| System status | 103.541 ms | 104.329 ms | 100.647 ms | 101.076 ms |
| Current-user process inventory | 11.426 ms | 12.348 ms | 20.728 ms | 22.624 ms |
| Workspace list | 0.230 ms | 0.264 ms | 0.034 ms | 0.047 ms |
| Read temporary 4 KiB file | 0.667 ms | 0.742 ms | 0.109 ms | 0.126 ms |
| Write temporary 4 KiB file | 5.395 ms | 6.864 ms | 0.708 ms | 1.242 ms |

The system-status workload includes the deliberate 100 ms `psutil.cpu_percent(interval=0.1)` sampling delay. Its roughly 100 ms wall time is therefore expected from the measurement design and is not a Python CPU hotspot. Process inventory and 4 KiB workspace operations also do not identify a compelling Rust candidate.

Artifacts:
- Windows report: `sia-python-baseline-windows.json` (GitHub Actions artifact ID `18014901835`).
- Linux report: `sia-python-baseline-linux.json` (GitHub Actions artifact ID `18014459130`).

The broader SIA CI workflow on this PR also encountered a pre-existing dependency-audit finding for Pillow 13.0.0 (CVE-2026-137940) in the main-line dependency set. This audit branch does not change Pillow or production dependencies; the separate existing security PR #69 addresses removal of the unused dependency. Do not attribute that failure to the benchmark helper.

## Sources inside this repository

- `README.md`
- `pyproject.toml`
- `src/el_agent/operations.py`
- `src/el_agent/diagnostics.py`
- `src/el_agent/runtime.py`
- `src/el_agent/providers.py`
- `src/el_agent/voice.py`
- `src/el_agent/hub.py`
- `android/src/main/cpp/CMakeLists.txt`
- `android/src/main/cpp/native_llama.cpp`
- `android/src/main/cpp/native_whisper.cpp`
- `docs/VOICE_ARCHITECTURE.md`
- `docs/SECURITY.md`
