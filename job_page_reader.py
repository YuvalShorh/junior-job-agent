import ipaddress
import socket
from urllib.parse import (
    parse_qsl,
    urlencode,
    urljoin,
    urlparse,
    urlunparse,
)

import httpx
from bs4 import BeautifulSoup


MAX_PAGE_BYTES = 2_000_000
MAX_PAGE_TEXT_LENGTH = 30_000
MAX_REDIRECTS = 5
TRACKING_QUERY_PARAMETERS = {
    "rcm",
    "ref",
    "trk",
}
PUBLIC_PAGE_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "he-IL,he;q=0.9,en;q=0.8",
}


def canonicalize_url(url: str) -> str:
    parsed_url = urlparse(url)
    query_parameters = [
        (key, value)
        for key, value in parse_qsl(
            parsed_url.query,
            keep_blank_values=True,
        )
        if not key.lower().startswith("utm_")
        and key.lower() not in TRACKING_QUERY_PARAMETERS
    ]

    return urlunparse(parsed_url._replace(
        query=urlencode(query_parameters),
        fragment="",
    ))


def validate_public_url(url: str) -> None:
    parsed_url = urlparse(url)

    if parsed_url.scheme not in {"http", "https"}:
        raise ValueError("Only HTTP and HTTPS links are supported")

    if not parsed_url.hostname:
        raise ValueError("The link does not contain a hostname")

    addresses = socket.getaddrinfo(
        parsed_url.hostname,
        parsed_url.port or 443,
        type=socket.SOCK_STREAM,
    )

    for address in addresses:
        ip_address = ipaddress.ip_address(address[4][0])

        if not ip_address.is_global:
            raise ValueError(
                "Links to local or private network addresses are blocked"
            )


def html_to_text(html: str, source_url: str) -> str:
    soup = BeautifulSoup(html, "html.parser")

    for element in soup([
        "script",
        "style",
        "noscript",
        "svg",
    ]):
        element.decompose()

    title = ""

    if soup.title and soup.title.string:
        title = soup.title.string.strip()

    description = ""
    description_tag = soup.find(
        "meta",
        attrs={"name": "description"},
    )

    if description_tag:
        description = str(
            description_tag.get("content", "")
        ).strip()

    page_text = " ".join(
        soup.get_text(" ", strip=True).split()
    )
    page_text = page_text[:MAX_PAGE_TEXT_LENGTH]

    return "\n".join([
        f"Source URL: {source_url}",
        f"Page title: {title}",
        f"Page description: {description}",
        "Page content:",
        page_text,
    ])


def read_job_page(url: str) -> str:
    current_url = canonicalize_url(url)

    with httpx.Client(
        headers=PUBLIC_PAGE_HEADERS,
        timeout=20,
        follow_redirects=False,
    ) as client:
        for _ in range(MAX_REDIRECTS + 1):
            validate_public_url(current_url)

            with client.stream("GET", current_url) as response:
                if response.is_redirect:
                    location = response.headers.get("location")

                    if not location:
                        raise ValueError(
                            "The page returned an invalid redirect"
                        )

                    current_url = urljoin(
                        current_url,
                        location,
                    )
                    current_url = canonicalize_url(current_url)
                    continue

                response.raise_for_status()

                content_type = response.headers.get(
                    "content-type",
                    "",
                ).lower()

                if not (
                    content_type.startswith("text/html")
                    or content_type.startswith("text/plain")
                ):
                    raise ValueError(
                        "The link does not point to a readable text page"
                    )

                chunks = []
                total_bytes = 0

                for chunk in response.iter_bytes():
                    total_bytes += len(chunk)

                    if total_bytes > MAX_PAGE_BYTES:
                        raise ValueError("The page is too large")

                    chunks.append(chunk)

                encoding = response.encoding or "utf-8"
                html = b"".join(chunks).decode(
                    encoding,
                    errors="replace",
                )

                return html_to_text(
                    html,
                    canonicalize_url(str(response.url)),
                )

    raise ValueError("The page contains too many redirects")
