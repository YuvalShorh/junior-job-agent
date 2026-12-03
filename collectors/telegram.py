import asyncio
import argparse
import logging
import os
import re
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse

from dotenv import load_dotenv
import httpx
from telethon import TelegramClient, events

from database import init_db, job_url_exists, migrate_db
from job_page_reader import read_job_page
from pipeline import process_message


PROJECT_ROOT = Path(__file__).resolve().parent.parent
LOG_PATH = PROJECT_ROOT / "telegram_collector.log"

logging.basicConfig(
    format=(
        "%(asctime)s - %(name)s - "
        "%(levelname)s - %(message)s"
    ),
    level=logging.INFO,
    handlers=[
        logging.FileHandler(
            LOG_PATH,
            encoding="utf-8",
        ),
        logging.StreamHandler(),
    ],
)

logger = logging.getLogger(__name__)

URL_PATTERN = re.compile(r"https?://[^\s<>\]\[()]+")
SESSION_PATH = PROJECT_ROOT / "telegram_user"
NON_JOB_HOSTS = {
    "paypal.com",
    "paypal.me",
    "www.paypal.com",
    "www.paypal.me",
}


@dataclass
class TelegramConfig:
    api_id: int
    api_hash: str
    phone: str
    source_chats: list[str | int]
    history_limit: int


def get_telegram_config(
    require_sources: bool = True
) -> TelegramConfig:
    load_dotenv()

    api_id_text = os.getenv("TELEGRAM_API_ID", "").strip()
    api_hash = os.getenv("TELEGRAM_API_HASH", "").strip()
    phone = os.getenv("TELEGRAM_PHONE", "").strip()
    source_chats_text = os.getenv(
        "TELEGRAM_SOURCE_CHATS",
        "",
    ).strip()
    history_limit_text = os.getenv(
        "TELEGRAM_HISTORY_LIMIT",
        "50",
    ).strip()

    if not api_id_text or not api_hash or not phone:
        raise RuntimeError(
            "TELEGRAM_API_ID, TELEGRAM_API_HASH and "
            "TELEGRAM_PHONE are required in .env"
        )

    if require_sources and not source_chats_text:
        raise RuntimeError(
            "TELEGRAM_SOURCE_CHATS is required in .env"
        )

    try:
        api_id = int(api_id_text)
        history_limit = int(history_limit_text)

    except ValueError as error:
        raise RuntimeError(
            "TELEGRAM_API_ID and TELEGRAM_HISTORY_LIMIT "
            "must be numbers"
        ) from error

    if history_limit < 0:
        raise RuntimeError(
            "TELEGRAM_HISTORY_LIMIT cannot be negative"
        )

    source_chats = []

    for source in source_chats_text.split(","):
        source = source.strip().lstrip("@")

        if not source:
            continue

        if source.lstrip("-").isdigit():
            source_chats.append(int(source))
        else:
            source_chats.append(source)

    if require_sources and not source_chats:
        raise RuntimeError(
            "TELEGRAM_SOURCE_CHATS does not contain valid sources"
        )

    return TelegramConfig(
        api_id=api_id,
        api_hash=api_hash,
        phone=phone,
        source_chats=source_chats,
        history_limit=history_limit,
    )


def extract_message_links(message: object) -> list[str]:
    links = set(URL_PATTERN.findall(
        getattr(message, "raw_text", "") or ""
    ))

    get_entities_text = getattr(
        message,
        "get_entities_text",
        None,
    )

    if get_entities_text is not None:
        for entity, visible_text in get_entities_text():
            entity_url = getattr(entity, "url", None)

            if entity_url:
                links.add(entity_url)
            elif visible_text.startswith(("http://", "https://")):
                links.add(visible_text)

    for row in getattr(message, "buttons", None) or []:
        for button in row:
            button_url = getattr(button, "url", None)

            if button_url:
                links.add(button_url)

    return sorted(links)


def is_candidate_job_link(url: str) -> bool:
    parsed_url = urlparse(url)
    hostname = (parsed_url.hostname or "").lower()
    path = parsed_url.path.lower()

    if hostname in NON_JOB_HOSTS:
        return False

    if hostname in {"t.me", "telegram.me"}:
        return not path.startswith("/boost/")

    return parsed_url.scheme in {"http", "https"}


async def process_telegram_message(message: object) -> None:
    chat_id = getattr(message, "chat_id", "unknown")
    message_id = getattr(message, "id", "unknown")
    raw_text = getattr(message, "raw_text", "") or ""
    links = [
        link
        for link in extract_message_links(message)
        if is_candidate_job_link(link)
    ]

    if not links:
        if raw_text.strip():
            await asyncio.to_thread(
                process_message,
                raw_text,
                f"telegram:{chat_id}:{message_id}",
            )

        return

    for link in links:
        if await asyncio.to_thread(job_url_exists, link):
            logger.info("Skipped known job URL: %s", link)
            continue

        try:
            page_text = await asyncio.to_thread(
                read_job_page,
                link,
            )
            await asyncio.to_thread(
                process_message,
                page_text,
                f"telegram:{chat_id}:{link}",
                link,
            )

        except (httpx.HTTPStatusError, ValueError) as error:
            logger.warning(
                "Could not read job link %s from chat %s: %s",
                link,
                chat_id,
                error,
            )

            if raw_text.strip():
                fallback_text = (
                    f"{raw_text}\n\n"
                    f"Job link: {link}"
                )
                await asyncio.to_thread(
                    process_message,
                    fallback_text,
                    f"telegram:{chat_id}:{message_id}",
                    link,
                )

        except Exception:
            logger.exception(
                "Unexpected failure for job link %s from chat %s",
                link,
                chat_id,
            )


async def run_collector(
    history_only: bool = False,
    history_limit: int | None = None,
) -> None:
    config = get_telegram_config()

    if history_limit is not None:
        config.history_limit = history_limit

    client = TelegramClient(
        str(SESSION_PATH),
        config.api_id,
        config.api_hash,
    )

    await client.start(phone=config.phone)

    source_entities = []

    for source_chat in config.source_chats:
        entity = await client.get_entity(source_chat)
        source_entities.append(entity)

        recent_messages = [
            message
            async for message in client.iter_messages(
                entity,
                limit=config.history_limit,
            )
        ]

        for message in reversed(recent_messages):
            await process_telegram_message(message)

    if history_only:
        logger.info("Telegram history scan completed")
        await client.disconnect()
        return

    @client.on(events.NewMessage(chats=source_entities))
    async def handle_new_message(event: events.NewMessage.Event) -> None:
        await process_telegram_message(event.message)

    logger.info(
        "Telegram collector is reading %s source chats",
        len(source_entities),
    )

    await client.run_until_disconnected()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--history-only",
        action="store_true",
        help="Process recent messages and exit",
    )
    parser.add_argument(
        "--history-limit",
        type=int,
        help="Override TELEGRAM_HISTORY_LIMIT for this run",
    )
    arguments = parser.parse_args()

    if (
        arguments.history_limit is not None
        and arguments.history_limit < 0
    ):
        parser.error("--history-limit cannot be negative")

    init_db()
    migrate_db()
    asyncio.run(run_collector(
        history_only=arguments.history_only,
        history_limit=arguments.history_limit,
    ))


if __name__ == "__main__":
    main()
