from pathlib import Path

from fastapi.testclient import TestClient

from el_agent.api import create_app
from el_agent.store import TaskStore

TOKEN = "test-token-that-is-long-enough-for-tests-123456789"


def _client(tmp_path: Path) -> TestClient:
    return TestClient(
        create_app(
            token=TOKEN,
            store=TaskStore(tmp_path / "tasks.db"),
            screenshots=tmp_path / "screens",
            workspace=tmp_path / "workspace",
        )
    )


def test_telegram_account_status_is_authenticated_and_masked(tmp_path, monkeypatch):
    monkeypatch.setattr("el_agent.api.has_telegram_account_credentials", lambda: True)
    client = _client(tmp_path)

    assert client.get("/v1/telegram-account/status").status_code == 401
    response = client.get(
        "/v1/telegram-account/status",
        headers={"Authorization": f"Bearer {TOKEN}"},
    )

    assert response.status_code == 200
    assert response.json() == {
        "configured": True,
        "mode": "local_only",
        "messaging_enabled": False,
    }
    assert "api_hash" not in response.text
    assert "session" not in response.text


def test_telegram_account_check_is_authenticated_and_read_only(tmp_path, monkeypatch):
    calls = []

    async def fake_check():
        calls.append("checked")
        return {"configured": True, "authorized": True}

    monkeypatch.setattr("el_agent.api.check_owner_account", fake_check)
    client = _client(tmp_path)

    assert client.get("/v1/telegram-account/check").status_code == 401
    response = client.get(
        "/v1/telegram-account/check",
        headers={"Authorization": f"Bearer {TOKEN}"},
    )

    assert response.status_code == 200
    assert response.json() == {"configured": True, "authorized": True}
    assert calls == ["checked"]


def test_telegram_account_vault_failure_is_sanitized(tmp_path, monkeypatch):
    from el_agent.credential_store import CredentialStoreError

    def fail():
        raise CredentialStoreError("private path and secret material")

    monkeypatch.setattr("el_agent.api.has_telegram_account_credentials", fail)
    client = _client(tmp_path)
    response = client.get(
        "/v1/telegram-account/status",
        headers={"Authorization": f"Bearer {TOKEN}"},
    )

    assert response.status_code == 503
    assert response.json()["detail"] == "Local Telegram credential vault is unavailable"
    assert "secret material" not in response.text
