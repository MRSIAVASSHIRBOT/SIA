# Telegram owner-account adapter (local-only)

## Status and scope

The owner-account MTProto adapter is optional, local-only, and disabled until the owner completes pairing on their own Windows device. The existing DANIK Cloudflare Worker remains the Telegram Bot API webhook owner. This adapter never starts Bot API polling and must not be hosted in Cloudflare Worker, D1, a shared server, or a bot chat.

The first increment is deliberately read-only:
- Pair a Telegram account interactively in the local terminal.
- Store the MTProto API ID, API hash, and session only in a dedicated Windows Credential Manager entry.
- Check whether the stored session is still authorized.
- Remove the local stored session on explicit confirmation.

It does not register update handlers, read dialogs or message history, send messages, automate replies, discover contacts, or run in the background. No session material or login code is accepted through Telegram messages, web forms, chat, environment logs, or repository files.

## Setup

Install the optional dependency on the owner's Windows device:

```powershell
python -m pip install -e ".[telegram-account]"
```

Run the local pairing flow:

```powershell
el-agent-telegram pair
```

The terminal asks for API ID, API hash, phone number, login code, and (if enabled) two-step verification password. Secret inputs are hidden. Do not paste them into ChatGPT or Telegram chats. The session is saved only after Telegram confirms authorization and the Windows Credential Manager write succeeds.

Inspect local metadata:

```powershell
el-agent-telegram status
el-agent-telegram check
```

Remove only the local credential:

```powershell
el-agent-telegram disconnect
```

Local deletion does not revoke an already-authorized Telegram session from Telegram's servers. Review Telegram's own active-session controls separately if server-side revocation is needed.

## Security boundaries

- Separate keyring service and username from SIA device credentials.
- Windows Credential Manager backend is explicitly verified; no plaintext or file fallback.
- MTProto client uses `receive_updates=False`, `auto_reconnect=False`, bounded retries and timeouts.
- No event handlers or message-sending methods are exposed by this adapter.
- All status output is metadata-only; secrets and session strings are never printed.
- The Worker webhook and local Bot API bridge remain unchanged. Never run a second Bot API poller alongside the active webhook.
- Do not enable auto-replies or messaging until a separate reviewed policy implements a narrow, consent-based allowlist, explicit owner action policy, rate limits, expiry, audit minimization and a kill switch.

## Release gates

Unit tests use a fake Telethon client and fake keyring. They prove code-path boundaries, not a real Telegram login or Windows Credential Manager acceptance. Physical Windows acceptance and a separately approved staging integration are still required before any live use.


## Optional dependency provenance

The initial optional adapter pins Telethon 1.46.0 rather than accepting an
unbounded 1.x update. The PyPI release page currently reports no provenance
attestation for this release. Keep the dependency optional, include it in CI
dependency audits, and review its release provenance/security status before
upgrading. The adapter is not installed by the standard SIA setup.
