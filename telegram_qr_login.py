import asyncio
import getpass
from pathlib import Path

import qrcode
from telethon import TelegramClient
from telethon.errors import SessionPasswordNeededError

from telegram_client import SESSION_PATH, get_telegram_config


QR_IMAGE_PATH = Path(__file__).parent / "telegram_login_qr.png"


async def login_with_qr() -> None:
    config = get_telegram_config(require_sources=False)

    client = TelegramClient(
        str(SESSION_PATH),
        config.api_id,
        config.api_hash,
    )

    await client.connect()

    try:
        if await client.is_user_authorized():
            print("Telegram is already connected.")
            return

        qr_login = await client.qr_login()
        qrcode.make(qr_login.url).save(QR_IMAGE_PATH)

        print(f"QR image created: {QR_IMAGE_PATH}")
        print(
            "In Telegram open Settings > Devices > "
            "Link Desktop Device, then scan the image."
        )
        print("Waiting for approval...")

        try:
            await qr_login.wait(timeout=60)

        except SessionPasswordNeededError:
            password = getpass.getpass(
                "Enter your Telegram two-step verification password: "
            )
            await client.sign_in(password=password)

        except TimeoutError:
            print(
                "The QR code expired before it was approved. "
                "Run the command again and scan it within 60 seconds."
            )
            return

        print("Telegram login completed successfully.")

    finally:
        await client.disconnect()

        if QR_IMAGE_PATH.exists():
            QR_IMAGE_PATH.unlink()


def main() -> None:
    asyncio.run(login_with_qr())


if __name__ == "__main__":
    main()
