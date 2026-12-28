# SIA

**Local-first personal device companion for Windows and Android**

SIA is the device-side companion in the MR_SIAVASH ecosystem. It provides bounded, owner-controlled local assistance while remaining useful without a KHERADVAR connection. The Windows implementation is the primary local runtime; the Android application is a companion/preview with its own foreground and platform permission boundaries.

The Python distribution and CLI retain the internal package name mr-siavash-el-agent / el-agent. This is an implementation identifier, not a separate product.

> Code merged into main, CI success, a generated APK, a live KHERADVAR connection and physical-device acceptance are different things. This README labels them separately.

## Product scope

SIA owns device-local execution and device-facing interaction:
- Windows local API, CLI, desktop control center and scheduler.
- Local task state and bounded workspace operations.
- Explicitly requested screenshots and a limited set of fixed application launches.
- Optional local/online/hybrid text intelligence and foreground voice interaction.
- Android companion with local planning, foreground actions, optional offline models and owner-controlled KHERADVAR pairing.
- Optional, scoped KHERADVAR task integration; KHERADVAR is not required for standalone core operation.

SIA is not a general-purpose remote shell, unrestricted automation framework, background surveillance service or arbitrary remote-control endpoint.

## Windows capabilities

### Local API and operator interface
- FastAPI service bound to 127.0.0.1 only.
- Cryptographically random local bearer token for authenticated control endpoints.
- Desktop control center that can start and use the local API.
- CLI commands for status, screenshots, application launch, task listing, scheduling and cancellation.
- Deterministic Persian/English command parsing for a small allowlist; unknown commands are rejected.

### Bounded device actions
- Explicit screenshot capture saved locally.
- Launch fixed aliases for Notepad, Calculator, Explorer, the default browser on a blank page, and ChatGPT at its fixed official URL.
- Schedule an allowed application launch up to 30 days ahead.
- List and cancel pending scheduled tasks.
- Read/list UTF-8 text files in the dedicated SIA workspace.
- File writes and deletes require explicit owner confirmation; traversal and symlinks are rejected and file size is bounded.
- Return a bounded process inventory for the current Windows user.
- Request graceful close only for a small fixed allowlist of applications after explicit owner confirmation. No force-termination fallback is used.

### Scheduling and recovery
- Tasks use ISO-8601 timestamps with UTC offsets.
- A task more than 24 hours overdue is marked missed instead of being unexpectedly launched.
- A task found running after a process restart is marked as an unknown outcome and is not automatically replayed.
- The runtime supervisor monitors the configured scheduler and optional KHERADVAR workers with bounded restart backoff.
- Authenticated runtime diagnostics expose sanitized lifecycle information rather than secrets or process command lines.

### Text and voice interaction
- Text modes include local, online and hybrid routing.
- Local inference is the default and targets a loopback Ollama endpoint when configured.
- Online/hybrid modes require explicit configuration and credentials stored through a supported OS credential store.
- Provider requests have bounded inputs/timeouts and do not silently fall back from local/private requests to cloud.
- Model output is untrusted text; it is not executed as shell, script or device-action instructions.
- Optional Windows voice support is foreground/push-to-talk and depends on optional voice dependencies and local setup.

## Android companion

The Android module provides a constrained companion experience rather than a full mirror of Windows. Implemented source capabilities include:
- Owner-initiated pairing with KHERADVAR using a one-time pairing code.
- Encrypted device credentials using Android Keystore-backed storage.
- Periodic heartbeat scheduling subject to Android WorkManager and battery/network constraints.
- Foreground, user-initiated opening of supported ChatGPT and browser aliases.
- A local structured planner that validates proposed steps against a typed capability policy.
- Separate owner confirmation for each executable step.
- User-selected document preview through Android's system picker; no broad storage permission is required.
- Optional offline model support, including native Whisper/GGUF runtime paths represented in the Android module.
- Foreground push-to-talk voice interaction with runtime microphone permission.
- Explicit task review before the supported KHERADVAR app.launch action.

### Android constraints
- No remote screenshot capture.
- No arbitrary package, executable, shell command or unrestricted URL launch.
- No background UI launch or unattended action execution.
- Each supported plan step requires a separate owner confirmation.
- KHERADVAR task claiming is foreground/manual and restricted to the exact paired device and granted scope.
- Files selected through the system picker remain on-device and are not automatically attached to cloud requests.
- Provider quotas, availability and data-use terms are external; do not submit confidential information to free-tier providers.

See docs/android-quickstart.md, docs/ANDROID_OFFLINE_MODELS.md and docs/android-capability-architecture.md.

## Optional KHERADVAR integration

Merged integration status on main:
- The bounded outbound Windows KHERADVAR task consumer is merged into main (PR #49). Pairing is heartbeat-only by default; polling starts only after the owner separately grants `app.launch` or `screen.capture`.
- The foreground-only owner-approved KHERADVAR `app.launch` consumer is merged for Android (PR #25).
- The L15 runtime-supervision slice and owner-confirmed Windows workspace/process operations are merged in PR #55.
- Live KHERADVAR Staging and physical-device acceptance remain pending.

SIA can pair with KHERADVAR, but local operation does not depend on it.
- Pairing is heartbeat-only by default.
- Device-advertised capabilities do not grant permission.
- Windows task polling starts only after the owner separately grants app.launch or screen.capture.
- Screenshot tasks require an additional task-level owner confirmation.
- Android task claiming is manual and foreground-only; the supported remote action is a restricted app.launch flow with on-device approval.
- Device/task identity, scopes, bounded leases and completion outcomes are validated.
- Ambiguous or expired actions are not automatically replayed.
- Shared memory synchronization is not enabled.

Live KHERADVAR Staging pairing, scope revocation/expiry and end-to-end device acceptance are separate release gates. A merged connector or green CI does not prove those live flows.

## Security boundaries

The implementation intentionally excludes:
- Arbitrary PowerShell, shell, Python or caller-supplied executable execution.
- Caller-supplied executable paths or arbitrary navigation URLs.
- Keystroke logging, clipboard collection, hidden screenshots, always-on microphone capture or camera capture.
- Unrestricted file-system access or broad Android storage access.
- Non-loopback exposure of the Windows local API.
- Unattended purchases, publishing, messaging or other consequential external actions.
- Silent provider escalation or automatic local-to-cloud fallback.

Windows workspace writes/deletes and process-close requests require owner confirmation. Process closing sends `WM_CLOSE` only to visible, allowlisted application windows and does not use a force-kill fallback. Android voice is foreground push-to-talk; no always-on wake-word listener is enabled.

Read docs/SECURITY.md and docs/trust-provenance.md before enabling integrations.

## Requirements

### Windows
- Windows 11 recommended; Windows 10 may work for supported operations.
- Python 3.11 or newer.
- A signed-in interactive desktop session for screenshots and GUI application launches.
- Optional Ollama installation/model for local inference.
- Optional audio devices and voice dependencies for voice interaction.

### Android
- Android 8.0 (API 26) or newer.
- Android Studio/JDK 17 and Android SDK 35 for local builds.
- A reachable HTTPS KHERADVAR origin only if pairing is being tested.

## Install on Windows

Recommended repository setup:

    Set-ExecutionPolicy -Scope Process Bypass
    .\install.ps1

The installer creates the Python environment, installs the package, initializes the local token and creates a desktop shortcut. Keep the one-time displayed token private.

Manual installation:

    py -3.11 -m venv .venv
    .\.venv\Scripts\Activate.ps1
    python -m pip install --upgrade pip
    python -m pip install -e ".[dev]"
    python -m el_agent setup

Optional voice dependencies:

    python -m pip install -e ".[voice]"

## Run on Windows

Start the desktop control center:

    .\.venv\Scripts\el-agent.exe gui

Or start the local API:

    .\.venv\Scripts\el-agent.exe serve

Useful CLI examples:

    .\.venv\Scripts\el-agent.exe status
    .\.venv\Scripts\el-agent.exe screenshot
    .\.venv\Scripts\el-agent.exe launch notepad
    .\.venv\Scripts\el-agent.exe launch calculator
    .\.venv\Scripts\el-agent.exe launch chatgpt
    .\.venv\Scripts\el-agent.exe tasks
    .\.venv\Scripts\el-agent.exe cancel TASK_ID

For scheduled launches, provide an ISO-8601 timestamp with an explicit offset:

    .\.venv\Scripts\el-agent.exe schedule chatgpt --at "2026-12-23T14:00:00+03:30"

## Build Android

From the repository root:

    gradle --no-daemon :android:assembleDebug

The debug APK is produced under android/build/outputs/apk/debug/. A CI artifact is not the same as a signed production release.

## Development and tests

Install development dependencies:

    python -m pip install -e ".[dev]"

Run Python tests and lint:

    pytest
    ruff check .

Build the Android debug variant:

    gradle --no-daemon :android:assembleDebug

Relevant CI workflows are under .github/workflows/ and include Python CI, Android build, Windows packaging, Scorecard and workflow-security checks.

## Verification status and known gaps

The repository contains automated API, CLI, security, scheduler, KHERADVAR-client, provider, credential-store, recovery and Android unit tests. The Windows task-consumer and Android foreground task-consumer code is present in main.

The following remain separate acceptance items unless a newer dated record proves otherwise:
1. Clean-install and interactive acceptance on a physical Windows 11 machine.
2. Physical Android pairing, voice, document-picker, offline-model and task-review acceptance.
3. Live KHERADVAR Staging pairing, scope grants, revocation, expiry and completion reconciliation.
4. Live provider smoke tests using owner-configured credentials.
5. Signed release packaging and update lifecycle beyond debug/CI artifacts.

Do not infer a successful physical-device test from a passing unit test, successful build or merged pull request.

## Repository map

    src/el_agent/        Windows Python runtime, API, CLI, scheduler and integrations
    android/             Android companion implementation and native model bindings
    app/                 Android application module and confirmation activity
    tests/               Python API, runtime, security, provider and recovery tests
    docs/                Architecture, security, voice, Android and phase audit documents
    .github/workflows/   CI, Android build, Windows package and security workflows
    install.ps1          Windows installer
    install-startup.ps1  Optional startup integration

## License and attribution

The Python package metadata declares MIT. Review repository notices and each bundled asset/model/third-party component before redistribution; their licenses may differ from the main package.
