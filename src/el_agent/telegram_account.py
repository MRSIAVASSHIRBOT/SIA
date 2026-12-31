"""Optional, local-only, read-only Telegram owner-account adapter.

This module intentionally exposes no message-sending, history-scraping, or
background-update APIs. The MTProto client is created with updates disabled.
"""
from __future__ import annotations

import asyncio
import platform
from collections.abc import Callable
from typing import Any

from el_agent import credential_store


class TelegramAccountError(RuntimeError):
    """Safe, user-facing error for the optional Telegram account adapter."""


def _telethon_types():
    try:
        from telethon import TelegramClient
        from telethon.sessions import StringSession
    except ImportError as exc:
        raise TelegramAccountError(
            "Telegram account support is optional. Install the 'telegram-account' extra first."
        ) from exc
    return TelegramClient, StringSession


def _validate_pairing_input(api_id: int | str, api_hash: str) -> int:
    credential_store._validate_telegram_account_credentials({
        "api_id": api_id,
        "api_hash": api_hash,
        "session_string": "temporary-validation-only",
    })
    return int(api_id)


async def pair_owner_account(
    api_id: int | str,
    api_hash: str,
    phone_number: str,
    code_callback: Callable[[str], str],
    password_callback: Callable[[], str],
) -> None:
    """Perform owner-initiated local login and persist only in Windows vault."""
    if platform.system() != "Windows":
        raise TelegramAccountError("Telegram owner-account pairing is supported only on Windows.")
    if not isinstance(phone_number, str) or not phone_number.strip():
        raise TelegramAccountError("A phone number is required for local Telegram login.")

    numeric_api_id = _validate_pairing_input(api_id, api_hash)
    TelegramClient, StringSession = _telethon_types()
    client = TelegramClient(
        StringSession(),
        numeric_api_id,
        api_hash,
        receive_updates=False,
        auto_reconnect=False,
        connection_retries=1,
        request_retries=0,
    )
    try:
        await asyncio.wait_for(
            client.start(
                phone=phone_number.strip(),
                code_callback=code_callback,
                password=password_callback,
                max_attempts=3,
            ),
            timeout=180,
        )
        if not await client.is_user_authorized():
            raise TelegramAccountError("Telegram did not authorize this local session.")
        session_string = client.session.save()
        credential_store.save_telegram_account_credentials({
            "api_id": numeric_api_id,
            "api_hash": api_hash,
            "session_string": session_string,
        })
    except TelegramAccountError:
        raise
    except Exception as exc:
        raise TelegramAccountError(
            "Telegram login or secure local storage failed. No credential value was displayed."
        ) from exc
    finally:
        await client.disconnect()


async def check_owner_account() -> dict[str, Any]:
    """Verify the stored session without reading chats or registering handlers."""
    credentials = credential_store.load_telegram_account_credentials()
    if credentials is None:
        return {"configured": False, "authorized": False}

    TelegramClient, StringSession = _telethon_types()
    client = TelegramClient(
        StringSession(credentials["session_string"]),
        credentials["api_id"],
        credentials["api_hash"],
        receive_updates=False,
        auto_reconnect=False,
        connection_retries=1,
        request_retries=0,
    )
    try:
        await asyncio.wait_for(client.connect(), timeout=20)
        authorized = bool(await client.is_user_authorized())
        return {"configured": True, "authorized": authorized}
    except Exception as exc:
        raise TelegramAccountError(
            "The local Telegram session could not be checked. Credential values were not exposed."
        ) from exc
    finally:
        await client.disconnect()
