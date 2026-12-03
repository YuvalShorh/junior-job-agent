import argparse
import re
from dataclasses import dataclass
from pathlib import Path

from database import init_db, migrate_db
from collectors.ingestion import (
    IngestionResult,
    extract_text_links,
    ingest_text_with_links,
)


MESSAGE_PATTERN = re.compile(
    r"^(?:\[)?"
    r"(?P<date>\d{1,2}[./]\d{1,2}[./]\d{2,4})"
    r",?\s+"
    r"(?P<time>\d{1,2}:\d{2}(?:\s?[APap][Mm])?)"
    r"(?:\])?\s+-\s+"
    r"(?P<sender>[^:]+):\s?"
    r"(?P<text>.*)$"
)

JOB_HINTS = {
    "job",
    "jobs",
    "position",
    "hiring",
    "developer",
    "engineer",
    "דרוש",
    "דרושה",
    "דרושים",
    "דרושות",
    "משרה",
    "משרות",
    "גיוס",
}


@dataclass
class WhatsAppMessage:
    date: str
    time: str
    sender: str
    text: str


def parse_whatsapp_export(text: str) -> list[WhatsAppMessage]:
    messages: list[WhatsAppMessage] = []
    current: WhatsAppMessage | None = None

    for raw_line in text.replace("\ufeff", "").splitlines():
        match = MESSAGE_PATTERN.match(raw_line)

        if match:
            if current is not None:
                messages.append(current)

            current = WhatsAppMessage(**match.groupdict())
        elif current is not None:
            current.text = f"{current.text}\n{raw_line}".strip()

    if current is not None:
        messages.append(current)

    return messages


def looks_like_job_message(text: str) -> bool:
    if extract_text_links(text):
        return True

    normalized = text.casefold()
    return len(text.strip()) >= 80 and any(
        hint in normalized for hint in JOB_HINTS
    )


def import_whatsapp_export(path: Path) -> IngestionResult:
    content = path.read_text(encoding="utf-8-sig")
    messages = parse_whatsapp_export(content)
    total = IngestionResult()

    for index, message in enumerate(messages, start=1):
        if not looks_like_job_message(message.text):
            continue

        result = ingest_text_with_links(
            message.text,
            f"whatsapp:{path.stem}:{index}",
        )
        total.saved += result.saved
        total.duplicate_or_not_job += result.duplicate_or_not_job
        total.failed += result.failed

    return total


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Import job posts from an exported WhatsApp chat.",
    )
    parser.add_argument("export", type=Path)
    args = parser.parse_args()

    init_db()
    migrate_db()
    result = import_whatsapp_export(args.export)
    print(
        "WhatsApp import completed: "
        f"saved={result.saved}, "
        f"duplicate_or_not_job={result.duplicate_or_not_job}, "
        f"failed={result.failed}"
    )


if __name__ == "__main__":
    main()
