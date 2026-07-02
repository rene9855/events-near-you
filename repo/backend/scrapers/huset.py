"""Scrape events from Huset's calendar."""

from __future__ import annotations

from typing import List, Optional

import httpx
from bs4 import BeautifulSoup

from backend.models import Event
from backend.scrapers.base import (
    DEFAULT_HEADERS,
    MONTH_MAP,
    parse_danish_date,
    slugify,
    within_window,
)

URL = "https://huset.dk/kalender"
CITY = "Aalborg"
SOURCE = "huset"
VENUE = "Huset"


async def fetch_huset_events(days_ahead: int = 60) -> List[Event]:
    async with httpx.AsyncClient(
        headers=DEFAULT_HEADERS,
        timeout=20.0,
        follow_redirects=True,
    ) as client:
        response = await client.get(URL)
        response.raise_for_status()
        html = response.text

    soup = BeautifulSoup(html, "html.parser")
    events: List[Event] = []

    for row in soup.select(".views-row"):
        node = row.select_one(".node-event")
        if not node:
            continue

        link = node.select_one(".field-name-title-field h3 a")
        if not link:
            continue

        title = link.get_text(strip=True)
        href = link.get("href") or ""
        page_url = href if href.startswith("http") else f"https://huset.dk{href}"

        date_text = ""
        date_el = node.select_one(".date-display-single")
        if date_el:
            date_text = date_el.get_text(strip=True)

        event_type = ""
        type_el = node.select_one(".field-name-field-event-type .field-item")
        if type_el:
            event_type = type_el.get_text(strip=True)

        start = _parse_huset_date(date_text) or parse_danish_date(date_text)
        if not start or not within_window(start, days_ahead):
            continue

        category = "music"
        lowered = f"{title} {event_type}".lower()
        if "quiz" in lowered or "øl" in lowered:
            category = "food"
        elif "teater" in lowered or "forestilling" in lowered:
            category = "culture"

        events.append(
            Event(
                id=slugify(f"{SOURCE}-{title}-{start.isoformat()}"),
                title=title,
                description=event_type or None,
                category=category,
                start=start,
                end=None,
                venue=VENUE,
                city=CITY,
                address="Rantzausgade 22, 9000 Aalborg",
                image_url=None,
                price=None,
                url=page_url,
                source=SOURCE,
                featured=False,
            )
        )

    return events


def _parse_huset_date(text: str):
    """Parse Huset format: 'ons 13. maj, 10.00'."""
    import re
    from datetime import datetime

    match = re.search(r"(\d{1,2})\.\s*(\w+),?\s*(\d{1,2})\.(\d{2})", text, re.I)
    if not match:
        return None

    day = int(match.group(1))
    month_name = match.group(2).lower()[:3]
    month = MONTH_MAP.get(month_name)
    if not month:
        return None

    hour = int(match.group(3))
    minute = int(match.group(4))

    from datetime import date

    year = date.today().year
    candidate = datetime(year, month, day, hour, minute)
    if candidate.date() < date.today():
        candidate = datetime(year + 1, month, day, hour, minute)
    return candidate
