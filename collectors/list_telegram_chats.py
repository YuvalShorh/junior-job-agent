import asyncio
import argparse
import sys

from telethon import TelegramClient, utils

from collectors.telegram import SESSION_PATH, get_telegram_config


def print_dialog(dialog: object) -> None:
    username = getattr(dialog.entity, "username", None)
    username_text = f"@{username}" if username else "-"
    entity_type = type(dialog.entity).__name__

    print(
        f"Name: {dialog.name} | "
        f"ID: {dialog.id} | "
        f"Username: {username_text} | "
        f"Type: {entity_type}"
    )


async def list_chats(configured_only: bool = False) -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(
            encoding="utf-8",
            errors="replace",
        )

    config = get_telegram_config(
        require_sources=configured_only
    )

    client = TelegramClient(
        str(SESSION_PATH),
        config.api_id,
        config.api_hash,
    )

    await client.start(phone=config.phone)

    print("\nAvailable Telegram chats:\n")

    if configured_only:
        dialogs = await client.get_dialogs()

        for source_chat in config.source_chats:
            entity = await client.get_entity(source_chat)
            entity_id = utils.get_peer_id(entity)
            matching_dialog = next(
                item
                for item in dialogs
                if item.id == entity_id
            )
            print_dialog(matching_dialog)

        await client.disconnect()
        return

    async for dialog in client.iter_dialogs():
        entity_type = type(dialog.entity).__name__
        is_bot = bool(getattr(dialog.entity, "bot", False))

        if entity_type == "User" and not is_bot:
            continue

        print_dialog(dialog)

    await client.disconnect()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--configured",
        action="store_true",
        help="Show only chats configured in .env",
    )
    arguments = parser.parse_args()

    asyncio.run(list_chats(arguments.configured))


if __name__ == "__main__":
    main()
