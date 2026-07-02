"""Scrape events from aalborg-events.ligeher.nu — Aalborg Kommune aggregator."""

from __future__ import annotations

import re
from datetime import datetime, date, timedelta
from typing import List, Optional

import httpx
from bs4 import BeautifulSoup

from backend.models import Event
from backend.scrapers.base import (
    DEFAULT_HEADERS,
    MONTH_MAP,
    CATEGORY_SLUG_MAP,
    slugify,
    within_window,
)

BASE_URL = "https://aalborg-events.ligeher.nu/"
CITY = "Aalborg"
SOURCE = "ligeher"


def _parse_ligeher_date(text: str) -> Optional[datetime]:
    """Parse dates like '29. Okt kl. 13-15' or '23. Jun kl. 11-13'."""
    text = text.strip()
    match = re.search(
        r"(\d{1,2})\.\s*(\w+)\s+kl\.\s*(\d{1,2})(?:[:\.](\d{2}))?(?:\s*[-–]\s*\d+)?",
        text, re.I
    )
    if not match:
        return None
    day = int(match.group(1))
    month_name = match.group(2).lower()[:3]
    month = MONTH_MAP.get(month_name)
    if not month:
        return None
    hour = int(match.group(3))
    minute = int(match.group(4) or 0)
    year = date.today().year
    candidate = datetime(year, month, day, hour, minute)
    if candidate.date() < date.today() - timedelta(days=1):
        candidate = datetime(year + 1, month, day, hour, minute)
    return candidate


def _guess_category(title: str, venue: str) -> str:
    text = (title + " " + venue).lower()
    if any(w in text for w in ["koncert", "musik", "jazz", "rock", "sang", "kor", "musikken"]):
        return "music"
    if any(w in text for w in ["sport", "løb", "fodbold", "fitness", "cykel", "svømning", "boldspil"]):
        return "sport"
    if any(w in text for w in ["stand-up", "comedy", "satire", "komik"]):
        return "comedy"
    if any(w in text for w in ["børn", "familie", "barn", "legestue", "cirkus"]):
        return "family"
    if any(w in text for w in ["mad", "smagning", "vin", "øl", "gastro", "food", "café"]):
        return "food"
    if any(w in text for w in ["workshop", "krea", "keramik", "maler", "strik", "sy", "maker"]):
        return "creative"
    if any(w in text for w in ["kunst", "teater", "museum", "udstilling", "foredrag", "film", "kulturhus", "bibliotek"]):
        return "culture"
    return "other"


async def fetch_ligeher_events(days_ahead: int = 60) -> List[Event]:
    async with httpx.AsyncClient(
        headers=DEFAULT_HEADERS,
        timeout=20.0,
        follow_redirects=True,
    ) as client:
        try:
            response = await client.get(BASE_URL)
            response.raise_for_status()
        except httpx.HTTPError:
            return []

    soup = BeautifulSoup(response.text, "html.parser")
    events: List[Event] = []

    for item in soup.select("li, .event-item, article"):
        text = item.get_text(" ", strip=True)
        if not text or len(text) < 10:
            continue

        # Each entry looks like: "Titel. Beskrivelse. DD. Mdr kl. HH-HH, Venue"
        date_match = re.search(
            r"(\d{1,2}\.\s*\w+\s+kl\.\s*\d{1,2}[^\,]*),\s*(.+)$", text
        )
        if not date_match:
            continue

        date_str = date_match.group(1)
        venue = date_match.group(2).strip()
        start = _parse_ligeher_date(date_str)
        if not start or not within_window(start, days_ahead):
            continue

        # Title is everything before the date
        title_part = text[: text.find(date_str)].strip().rstrip(".")
        if not title_part or len(title_part) < 3:
            continue

        # Split title from description on first sentence break
        sentences = re.split(r"(?<=[.!?])\s+", title_part, maxsplit=1)
        title = sentences[0].strip()
        desc = sentences[1].strip() if len(sentences) > 1 else None

        link = item.find("a")
        url = link["href"] if link and link.get("href") else None
        if url and url.startswith("/"):
            url = BASE_URL.rstrip("/") + url

        category = _guess_category(title, venue)
        event_id = slugify(f"{SOURCE}-{title}-{start.isoformat()}-{venue}")

        events.append(Event(
            id=event_id,
            title=title,
            description=desc,
            category=category,
            start=start,
            venue=venue,
            city=CITY,
            url=url,
            source=SOURCE,
            featured=False,
        ))

    return events
