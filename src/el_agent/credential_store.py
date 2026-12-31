"""OS-backed storage for Hub and Telegram owner-account credentials.

Windows production installs use Windows Credential Manager via Python keyring.
Telegram MTProto credentials use a separate service/username pair and are never
written to the Hub credential record, local JSON files, D1, or logs.
"""
from __future__ import annotations

import json
import platform
import re
from typing import Any

SERVICE_NAME = "MR_SIAVASH_EL_AGENT"
CREDENTIAL_USERNAME = "hub-device-credentials"

TELEGRAM_SERVICE_NAME = "MR_SIAVASH_EL_AGENT_TELEGRAM"
TELEGRAM_CREDENTIAL_USERNAME = "owner-account-session"
_TELEGRAM_API_ID_RE = re.compile(r"^[0-9]{1,12}$")
_TELEGRAM_API_HASH_RE = re.compile(r"^[0-9a-fA-F]{32}$")
_TELEGRAM_SESSION_MAX_LENGTH = 4096


class CredentialStoreError(RuntimeError):
    """Raised when credentials cannot be stored in the OS credential vault."""


def _windows_keyring():
    try:
        import keyring
    except ImportError as exc:  # pragma: no cover - Windows packaging guard
        raise CredentialStoreError(
            "Windows Credential Manager support is unavailable; install the packaged keyring dependency."
        ) from exc

    try:
        from keyring.backends.Windows import WinVaultKeyring
    except ImportError as exc:
        raise CredentialStoreError(
            "The trusted Windows Credential Manager backend is unavailable."
        ) from exc

    backend = keyring.get_keyring()
    if not isinstance(backend, WinVaultKeyring):
        raise CredentialStoreError(
            "No trusted Windows Credential Manager backend is active; credentials were not written."
        )
    return keyring


def save_credentials(credentials: dict[str, Any]) -> None:
    if platform.system() == "Windows":
        keyring = _windows_keyring()
        serialized = json.dumps(credentials, ensure_ascii=False, separators=(",", ":"))
        try:
            keyring.set_password(SERVICE_NAME, CREDENTIAL_USERNAME, serialized)
        except Exception as exc:
            raise CredentialStoreError("Could not save Hub credentials to Windows Credential Manager.") from exc
        return
    raise CredentialStoreError("File-backed credential storage must be handled by the non-Windows development adapter.")


def load_credentials() -> dict[str, Any] | None:
    if platform.system() == "Windows":
        keyring = _windows_keyring()
        try:
            serialized = keyring.get_password(SERVICE_NAME, CREDENTIAL_USERNAME)
        except Exception as exc:
            raise CredentialStoreError("Could not read Hub credentials from Windows Credential Manager.") from exc
        if serialized is None:
            return None
        try:
            value = json.loads(serialized)
        except json.JSONDecodeError as exc:
            raise CredentialStoreError("Windows Credential Manager contains invalid Hub credential data.") from exc
        if not isinstance(value, dict):
            raise CredentialStoreError("Windows Credential Manager contains an invalid credential record.")
        return value
    raise CredentialStoreError("File-backed credential storage must be handled by the non-Windows development adapter.")


def has_credentials() -> bool:
    """Check Hub vault occupancy without decoding its value."""
    if platform.system() == "Windows":
        keyring = _windows_keyring()
        try:
            return keyring.get_password(SERVICE_NAME, CREDENTIAL_USERNAME) is not None
        except Exception as exc:
            raise CredentialStoreError("Could not inspect Hub credentials in Windows Credential Manager.") from exc
    raise CredentialStoreError("File-backed credential storage is handled by the non-Windows development adapter.")


def delete_credentials() -> None:
    if platform.system() == "Windows":
        keyring = _windows_keyring()
        try:
            if keyring.get_password(SERVICE_NAME, CREDENTIAL_USERNAME) is not None:
                keyring.delete_password(SERVICE_NAME, CREDENTIAL_USERNAME)
        except Exception as exc:
            raise CredentialStoreError("Could not delete Hub credentials from Windows Credential Manager.") from exc
        return
    raise CredentialStoreError("File-backed credential storage is handled by the non-Windows development adapter.")


def _validate_telegram_account_credentials(credentials: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(credentials, dict):
        raise CredentialStoreError("Telegram account credentials must be an object.")

    api_id = credentials.get("api_id")
    api_hash = credentials.get("api_hash")
    session_string = credentials.get("session_string")

    if isinstance(api_id, bool) or not isinstance(api_id, (int, str)):
        raise CredentialStoreError("Telegram API ID must be a positive integer.")
    api_id_text = str(api_id)
    if not _TELEGRAM_API_ID_RE.fullmatch(api_id_text) or int(api_id_text) <= 0:
        raise CredentialStoreError("Telegram API ID must be a positive integer.")
    if not isinstance(api_hash, str) or not _TELEGRAM_API_HASH_RE.fullmatch(api_hash):
        raise CredentialStoreError("Telegram API hash must be a 32-character hexadecimal value.")
    if (
        not isinstance(session_string, str)
        or not session_string.strip()
        or len(session_string) > _TELEGRAM_SESSION_MAX_LENGTH
    ):
        raise CredentialStoreError("Telegram session string is empty or exceeds the allowed size.")

    return {
        "version": 1,
        "api_id": int(api_id_text),
        "api_hash": api_hash,
        "session_string": session_string,
    }


def save_telegram_account_credentials(credentials: dict[str, Any]) -> None:
    """Save validated MTProto credentials to a separate Windows vault entry.

    Call only after a successful owner-initiated local login. Never log or
    return the serialized credential record.
    """
    value = _validate_telegram_account_credentials(credentials)
    if platform.system() != "Windows":
        raise CredentialStoreError("Telegram account credentials require Windows Credential Manager.")
    keyring = _windows_keyring()
    serialized = json.dumps(value, ensure_ascii=True, separators=(",", ":"))
    try:
        keyring.set_password(TELEGRAM_SERVICE_NAME, TELEGRAM_CREDENTIAL_USERNAME, serialized)
    except Exception as exc:
        raise CredentialStoreError("Could not save Telegram account credentials to Windows Credential Manager.") from exc


def load_telegram_account_credentials() -> dict[str, Any] | None:
    """Load the MTProto credential bundle from the dedicated Windows vault entry."""
    if platform.system() != "Windows":
        raise CredentialStoreError("Telegram account credentials require Windows Credential Manager.")
    keyring = _windows_keyring()
    try:
        serialized = keyring.get_password(TELEGRAM_SERVICE_NAME, TELEGRAM_CREDENTIAL_USERNAME)
    except Exception as exc:
        raise CredentialStoreError("Could not read Telegram account credentials from Windows Credential Manager.") from exc
    if serialized is None:
        return None
    try:
        value = json.loads(serialized)
    except json.JSONDecodeError as exc:
        raise CredentialStoreError("Windows Credential Manager contains invalid Telegram credential data.") from exc
    if not isinstance(value, dict) or value.get("version") != 1:
        raise CredentialStoreError("Windows Credential Manager contains an unsupported Telegram credential record.")
    return _validate_telegram_account_credentials(value)


def has_telegram_account_credentials() -> bool:
    """Check Telegram vault occupancy without decoding or exposing its value."""
    if platform.system() != "Windows":
        raise CredentialStoreError("Telegram account credentials require Windows Credential Manager.")
    keyring = _windows_keyring()
    try:
        return keyring.get_password(TELEGRAM_SERVICE_NAME, TELEGRAM_CREDENTIAL_USERNAME) is not None
    except Exception as exc:
        raise CredentialStoreError("Could not inspect Telegram credentials in Windows Credential Manager.") from exc


def delete_telegram_account_credentials() -> None:
    """Idempotently delete only the Telegram owner-account vault entry."""
    if platform.system() != "Windows":
        raise CredentialStoreError("Telegram account credentials require Windows Credential Manager.")
    keyring = _windows_keyring()
    try:
        if keyring.get_password(TELEGRAM_SERVICE_NAME, TELEGRAM_CREDENTIAL_USERNAME) is not None:
            keyring.delete_password(TELEGRAM_SERVICE_NAME, TELEGRAM_CREDENTIAL_USERNAME)
    except Exception as exc:
        raise CredentialStoreError("Could not delete Telegram account credentials from Windows Credential Manager.") from exc
