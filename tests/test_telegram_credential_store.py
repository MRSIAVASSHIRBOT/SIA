import json

import pytest

from el_agent import credential_store


class FakeKeyring:
    def __init__(self):
        self.values = {}

    def set_password(self, service, username, password):
        self.values[(service, username)] = password

    def get_password(self, service, username):
        return self.values.get((service, username))

    def delete_password(self, service, username):
        self.values.pop((service, username), None)


def _install_windows_fake(monkeypatch):
    fake = FakeKeyring()
    monkeypatch.setattr(credential_store.platform, "system", lambda: "Windows")
    monkeypatch.setattr(credential_store, "_windows_keyring", lambda: fake)
    return fake


def test_telegram_credentials_round_trip_in_separate_vault_entry(monkeypatch):
    fake = _install_windows_fake(monkeypatch)
    credentials = {
        "api_id": 123456,
        "api_hash": "a" * 32,
        "session_string": "private-session-material",
    }

    credential_store.save_telegram_account_credentials(credentials)

    key = (
        credential_store.TELEGRAM_SERVICE_NAME,
        credential_store.TELEGRAM_CREDENTIAL_USERNAME,
    )
    assert key in fake.values
    assert (credential_store.SERVICE_NAME, credential_store.CREDENTIAL_USERNAME) not in fake.values
    assert credential_store.load_telegram_account_credentials() == {
        "version": 1,
        **credentials,
    }


def test_telegram_credentials_validate_before_write(monkeypatch):
    fake = _install_windows_fake(monkeypatch)

    with pytest.raises(credential_store.CredentialStoreError):
        credential_store.save_telegram_account_credentials({
            "api_id": 0,
            "api_hash": "a" * 32,
            "session_string": "session",
        })
    with pytest.raises(credential_store.CredentialStoreError):
        credential_store.save_telegram_account_credentials({
            "api_id": 123,
            "api_hash": "not-a-valid-hash",
            "session_string": "session",
        })
    with pytest.raises(credential_store.CredentialStoreError):
        credential_store.save_telegram_account_credentials({
            "api_id": 123,
            "api_hash": "a" * 32,
            "session_string": "",
        })

    assert fake.values == {}


def test_telegram_credentials_presence_and_idempotent_delete(monkeypatch):
    fake = _install_windows_fake(monkeypatch)
    assert credential_store.has_telegram_account_credentials() is False

    credential_store.save_telegram_account_credentials({
        "api_id": 123,
        "api_hash": "b" * 32,
        "session_string": "session",
    })
    assert credential_store.has_telegram_account_credentials() is True

    credential_store.delete_telegram_account_credentials()
    credential_store.delete_telegram_account_credentials()
    assert credential_store.has_telegram_account_credentials() is False


def test_telegram_credentials_fail_closed_off_windows(monkeypatch):
    monkeypatch.setattr(credential_store.platform, "system", lambda: "Linux")
    with pytest.raises(credential_store.CredentialStoreError):
        credential_store.save_telegram_account_credentials({
            "api_id": 123,
            "api_hash": "c" * 32,
            "session_string": "session",
        })
    with pytest.raises(credential_store.CredentialStoreError):
        credential_store.load_telegram_account_credentials()
