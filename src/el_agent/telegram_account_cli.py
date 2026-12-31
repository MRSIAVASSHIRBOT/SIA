"""Local terminal commands for the optional Telegram owner-account adapter."""
from __future__ import annotations

import argparse
import asyncio
import getpass
import json
import sys

from el_agent.credential_store import (
    CredentialStoreError,
    delete_telegram_account_credentials,
    has_telegram_account_credentials,
)
from el_agent.telegram_account import (
    TelegramAccountError,
    check_owner_account,
    pair_owner_account,
)


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="el-agent-telegram",
        description="Local-only, read-only Telegram owner-account session management",
    )
    actions = parser.add_subparsers(dest="action", required=True)
    actions.add_parser("pair", help="Pair this Windows device using hidden local prompts")
    actions.add_parser("status", help="Show whether a local session is stored")
    actions.add_parser("check", help="Verify authorization without reading chats")
    actions.add_parser("disconnect", help="Delete only the local session after confirmation")
    args = parser.parse_args()

    try:
        if args.action == "status":
            print(json.dumps({"configured": has_telegram_account_credentials()}, indent=2))
            return
        if args.action == "check":
            print(json.dumps(asyncio.run(check_owner_account()), indent=2))
            return
        if args.action == "disconnect":
            confirmation = input(
                "Type DELETE LOCAL SESSION to remove only the saved local session: "
            )
            if confirmation != "DELETE LOCAL SESSION":
                raise SystemExit("Local Telegram session removal cancelled.")
            delete_telegram_account_credentials()
            print(
                "Local session removed. This does not revoke the session from Telegram's servers."
            )
            return

        api_id = input("Telegram API ID: ").strip()
        api_hash = getpass.getpass("Telegram API hash (hidden): ").strip()
        phone_number = getpass.getpass("Phone number including country code (hidden): ").strip()

        async def run_pairing() -> None:
            await pair_owner_account(
                api_id,
                api_hash,
                phone_number,
                code_callback=lambda _phone: getpass.getpass(
                    "Telegram login code (hidden): "
                ),
                password_callback=lambda: getpass.getpass(
                    "Telegram two-step verification password (hidden): "
                ),
            )

        asyncio.run(run_pairing())
        print("Telegram session verified and stored in Windows Credential Manager.")
    except (TelegramAccountError, CredentialStoreError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        raise SystemExit(1) from exc


if __name__ == "__main__":
    main()
