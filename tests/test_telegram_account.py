import sys
import types

import pytest

from el_agent import credential_store, telegram_account


class FakeSession:
    def __init__(self, value=""):
        self.value = value

    def save(self):
        return "opaque-session-value"


class FakeTelegramClient:
    instances = []

    def __init__(self, session, api_id, api_hash, **kwargs):
        self.session = session
        self.api_id = api_id
        self.api_hash = api_hash
        self.kwargs = kwargs
        self.started_with = None
        self.disconnected = False
        self.authorized = True
        self.__class__.instances.append(self)

    async def start(self, **kwargs):
        self.started_with = kwargs

    async def connect(self):
        return None

    async def is_user_authorized(self):
        return self.authorized

    async def disconnect(self):
        self.disconnected = True


def install_fake_telethon(monkeypatch):
    FakeTelegramClient.instances = []
    package = types.ModuleType("telethon")
    package.TelegramClient = FakeTelegramClient
    sessions = types.ModuleType("telethon.sessions")
    sessions.StringSession = FakeSession
    monkeypatch.setitem(sys.modules, "telethon", package)
    monkeypatch.setitem(sys.modules, "telethon.sessions", sessions)


def test_pairing_stores_session_without_enabling_updates(monkeypatch):
    install_fake_telethon(monkeypatch)
    monkeypatch.setattr(telegram_account.platform, "system", lambda: "Windows")
    saved = {}
    monkeypatch.setattr(
        credential_store,
        "save_telegram_account_credentials",
        lambda value: saved.update(value),
    )

    async def run():
        await telegram_account.pair_owner_account(
            123456,
            "a" * 32,
            "+10000000000",
            lambda _phone: "00000",
            lambda: "two-step-secret",
        )

    import asyncio
    asyncio.run(run())

    client = FakeTelegramClient.instances[-1]
    assert client.kwargs["receive_updates"] is False
    assert client.kwargs["auto_reconnect"] is False
    assert client.started_with["max_attempts"] == 3
    assert saved["session_string"] == "opaque-session-value"
    assert saved["api_hash"] == "a" * 32
    assert client.disconnected is True


def test_check_reads_authorization_only_and_disconnects(monkeypatch):
    install_fake_telethon(monkeypatch)
    monkeypatch.setattr(
        credential_store,
        "load_telegram_account_credentials",
        lambda: {
            "api_id": 123456,
            "api_hash": "b" * 32,
            "session_string": "opaque-session-value",
        },
    )

    import asyncio
    result = asyncio.run(telegram_account.check_owner_account())

    client = FakeTelegramClient.instances[-1]
    assert result == {"configured": True, "authorized": True}
    assert client.kwargs["receive_updates"] is False
    assert client.disconnected is True


def test_check_without_credentials_does_not_import_telethon(monkeypatch):
    monkeypatch.setattr(credential_store, "load_telegram_account_credentials", lambda: None)
    result = __import__("asyncio").run(telegram_account.check_owner_account())
    assert result == {"configured": False, "authorized": False}


def test_pairing_fails_closed_off_windows(monkeypatch):
    monkeypatch.setattr(telegram_account.platform, "system", lambda: "Linux")

    async def run():
        with pytest.raises(telegram_account.TelegramAccountError):
            await telegram_account.pair_owner_account(
                123456, "c" * 32, "+10000000000", lambda _phone: "00000", lambda: "password"
            )

    __import__("asyncio").run(run())
