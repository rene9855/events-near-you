"""Scrape events from Skråen's listing pages."""

from __future__ import annotations

import re
from typing import List

import httpx
from bs4 import BeautifulSoup

from backend.models import Event
from backend.scrapers.base import DEFAULT_HEADERS, slugify, within_window

BASE_URL = "https://skraaen.dk/arrangementer/?sf_data=results&sf_paged="
CITY = "Aalborg"
SOURCE = "skraaen"
VENUE = "Skråen"
MAX_PAGES = 5


async def fetch_skraaen_events(days_ahead: int = 60) -> List[Event]:
    events: List[Event] = []

    async with httpx.AsyncClient(
        headers=DEFAULT_HEADERS,
        timeout=20.0,
        follow_redirects=True,
    ) as client:
        for page in range(1, MAX_PAGES + 1):
            response = await client.get(f"{BASE_URL}{page}")
            response.raise_for_status()
            soup = BeautifulSoup(response.text, "html.parser")
            items = soup.select("article.event-item")
            if not items:
                break

            for item in items:
                link = item.select_one(".event-info h2 a")
                if not link:
                    continue

                title = link.get_text(strip=True)
                page_url = link.get("href") or ""
                date_el = item.select_one(".event-type h4")
                price_el = item.select_one(".event-price h4")
                date_text = date_el.get_text(strip=True) if date_el else ""
                price = price_el.get_text(strip=True) if price_el else None

                start = _parse_skraaen_date(date_text)
                if not start or not within_window(start, days_ahead):
                    continue

                event_id = slugify(f"{SOURCE}-{title}-{start.isoformat()}")
                if any(e.id == event_id for e in events):
                    continue

                events.append(
                    Event(
                        id=event_id,
                        title=title,
                        description=None,
                        category="music",
                        start=start,
                        end=None,
                        venue=VENUE,
                        city=CITY,
                        address="Musikkens Plads 1, 9000 Aalborg",
                        image_url=None,
                        price=price,
                        url=page_url,
                        source=SOURCE,
                        featured=False,
                    )
                )

    return events


def _parse_skraaen_date(text: str):
    from datetime import datetime

    match = re.match(r"(\d{2})\.(\d{2})\.(\d{4})", text.strip())
    if not match:
        return None
    day, month, year = int(match.group(1)), int(match.group(2)), int(match.group(3))
    return datetime(year, month, day, 20, 0)
