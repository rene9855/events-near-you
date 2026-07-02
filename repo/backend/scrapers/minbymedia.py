"""Scrape events from event.minbymedia.dk — MigogAalborg's ticket platform."""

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
    slugify,
    within_window,
)

BASE_URL = "https://event.minbymedia.dk/"
AALBORG_URL = "https://event.minbymedia.dk/shop/catalog/aalborg-c98"
CITY = "Aalborg"
SOURCE = "minbymedia"


def _parse_minbymedia_date(text: str) -> Optional[datetime]:
    """Parse dates like '3. juli 2026', 'Fredag den 26. september', '24. oktober'."""
    text = text.strip()

    # "3. juli 2026" or "24. oktober & 25. oktober"
    match = re.search(
        r"(\d{1,2})\.\s*(\w+)(?:\s+(\d{4}))?", text, re.I
    )
    if match:
        day = int(match.group(1))
        month_name = match.group(2).lower()[:3]
        month = MONTH_MAP.get(month_name)
        if not month:
            return None
        year = int(match.group(3)) if match.group(3) else date.today().year
        try:
            candidate = datetime(year, month, day, 19, 0)
        except ValueError:
            return None
        if candidate.date() < date.today() - timedelta(days=1):
            if not match.group(3):
                candidate = datetime(year + 1, month, day, 19, 0)
        return candidate

    return None


def _guess_category(title: str, desc: str) -> str:
    text = (title + " " + desc).lower()
    if any(w in text for w in ["koncert", "musik", "jazz", "festival", "sang"]):
        return "music"
    if any(w in text for w in ["sport", "løb", "fodbold"]):
        return "sport"
    if any(w in text for w in ["stand-up", "comedy", "komik"]):
        return "comedy"
    if any(w in text for w in ["børn", "familie"]):
        return "family"
    if any(w in text for w in ["mad", "dining", "vin", "øl", "smagning", "food", "gastro"]):
        return "food"
    if any(w in text for w in ["workshop", "krea", "keramik"]):
        return "creative"
    if any(w in text for w in ["kunst", "teater", "udstilling", "foredrag", "kultur"]):
        return "culture"
    return "other"


async def fetch_minbymedia_events(days_ahead: int = 60) -> List[Event]:
    async with httpx.AsyncClient(
        headers=DEFAULT_HEADERS,
        timeout=20.0,
        follow_redirects=True,
    ) as client:
        try:
            response = await client.get(AALBORG_URL)
            response.raise_for_status()
        except httpx.HTTPError:
            return []

    soup = BeautifulSoup(response.text, "html.parser")
    events: List[Event] = []

    # Each event is in an <article> or a card-like block with h3 title
    for card in soup.select("article, .product, .event-card, section > div"):
        title_el = card.find(["h2", "h3", "h4"])
        if not title_el:
            continue
        title = title_el.get_text(strip=True)
        if not title or len(title) < 3:
            continue

        # Grab all text for date parsing
        full_text = card.get_text(" ", strip=True)

        # Find price
        price = None
        price_match = re.search(r"Pris\s*(fra)?\s*([\d\.]+)\s*kr", full_text, re.I)
        if price_match:
            prefix = "Fra " if price_match.group(1) else ""
            price = f"{prefix}{price_match.group(2)} kr."

        # Parse date from card text
        start = _parse_minbymedia_date(full_text)
        if not start:
            continue
        if not within_window(start, days_ahead):
            continue

        # Get link
        link = card.find("a", href=True)
        url = None
        if link:
            href = link["href"]
            url = href if href.startswith("http") else BASE_URL.rstrip("/") + href

        # Description from sub-headings or paragraphs
        desc_el = card.find(["h4", "p"])
        desc = desc_el.get_text(strip=True) if desc_el else None
        if desc == title:
            desc = None

        category = _guess_category(title, desc or "")
        event_id = slugify(f"{SOURCE}-{title}-{start.isoformat()}")

        events.append(Event(
            id=event_id,
            title=title,
            description=desc,
            category=category,
            start=start,
            venue="Se link",
            city=CITY,
            price=price,
            url=url,
            source=SOURCE,
            featured=False,
        ))

    return events
