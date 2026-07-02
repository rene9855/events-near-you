"""Scrape events from Migog city calendars."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta
from typing import Dict, List, Optional
from urllib.parse import urljoin

import httpx
from bs4 import BeautifulSoup

from backend.models import Event, EventCategory
from backend.scrapers.base import DEFAULT_HEADERS, event_from_json_ld, extract_json_ld_events, within_window

CITY_SITES: Dict[str, Dict[str, str]] = {
    "københavn": {"domain": "https://migogkbh.dk", "name": "MigogKBH"},
    "koebenhavn": {"domain": "https://migogkbh.dk", "name": "MigogKBH"},
    "copenhagen": {"domain": "https://migogkbh.dk", "name": "MigogKBH"},
    "aarhus": {"domain": "https://migogaarhus.dk", "name": "MigogAarhus"},
    "odense": {"domain": "https://migogodense.dk", "name": "MigogOdense"},
}

SPORT_KEYWORDS = (
    "sport",
    "løb",
    "loeb",
    "run",
    "race",
    "races",
    "marathon",
    "triathlon",
    "fodbold",
    "football",
    "håndbold",
    "haandbold",
    "cyk",
    "fitness",
    "yoga",
    "bevægelse",
    "bevaegelse",
    "træning",
    "traening",
)

MUSIC_KEYWORDS = (
    "koncert",
    "concert",
    "musik",
    "jazz",
    "klassisk",
    "opera",
    "festival",
    "live",
    "band",
)

CULTURE_KEYWORDS = (
    "kultur",
    "kunst",
    "teater",
    "show",
    "forestilling",
    "film",
    "museum",
    "udstilling",
    "foredrag",
    "arkitektur",
)

FOOD_KEYWORDS = (
    "mad",
    "middag",
    "brunch",
    "frokost",
    "smagning",
    "vin",
    "øl",
    "ol",
    "restaurant",
    "cafe",
    "kaffe",
)

FAMILY_KEYWORDS = ("børn", "boern", "familie", "kids", "junior")
CREATIVE_KEYWORDS = ("workshop", "krea", "kreativ", "design", "håndværk", "haandvaerk", "keramik")


def _slug_for_city(city: str) -> Optional[str]:
    return CITY_SITES.get(city.strip().lower())


def _classify_event(text: str) -> EventCategory:
    lowered = text.lower()
    if any(keyword in lowered for keyword in SPORT_KEYWORDS):
        return "sport"
    if any(keyword in lowered for keyword in MUSIC_KEYWORDS):
        return "music"
    if any(keyword in lowered for keyword in CULTURE_KEYWORDS):
        return "culture"
    if any(keyword in lowered for keyword in FOOD_KEYWORDS):
        return "food"
    if any(keyword in lowered for keyword in FAMILY_KEYWORDS):
        return "family"
    if any(keyword in lowered for keyword in CREATIVE_KEYWORDS):
        return "creative"
    return "other"


def _extract_event_urls(listing_html: str, base_url: str) -> List[str]:
    soup = BeautifulSoup(listing_html, "html.parser")
    anchors = soup.select('main a[href*="/kalender/begivenhed/"]')
    urls: List[str] = []
    seen: set[str] = set()

    for anchor in anchors:
        href = anchor.get("href") or ""
        if not href:
            continue
        url = urljoin(base_url, href)
        if url in seen:
            continue
        seen.add(url)
        urls.append(url)

    return urls[:8]


def _is_relevant_window(event: Event, days_ahead: int) -> bool:
    now = datetime.now()
    future_limit = now + timedelta(days=days_ahead)
    if within_window(event.start, days_ahead):
        return True
    if event.end and now - timedelta(hours=6) <= event.end <= future_limit:
        return True
    return False


async def fetch_migog_events(city: str, days_ahead: int = 60) -> List[Event]:
    site = _slug_for_city(city)
    if not site:
        return []

    base_url = site["domain"]
    listing_url = f"{base_url}/kalender/"

    async with httpx.AsyncClient(
        headers=DEFAULT_HEADERS,
        timeout=20.0,
        follow_redirects=True,
    ) as client:
        try:
            listing_response = await client.get(listing_url)
            listing_response.raise_for_status()
        except httpx.HTTPError:
            return []

        event_urls = _extract_event_urls(listing_response.text, base_url)
        if not event_urls:
            return []

        responses = await asyncio.gather(
            *(client.get(url) for url in event_urls),
            return_exceptions=True,
        )

    events: List[Event] = []
    seen_ids: set[str] = set()

    for event_url, response in zip(event_urls, responses):
        if isinstance(response, Exception):
            continue
        if response.status_code != 200:
            continue

        for node in extract_json_ld_events(response.text):
            category = _classify_event(
                " ".join(
                    [
                        str(node.get("name") or ""),
                        str(node.get("description") or ""),
                    ]
                )
            )
            event = event_from_json_ld(
                node,
                source="migog",
                city=city,
                url=event_url,
                category=category,
            )
            if not event or not _is_relevant_window(event, days_ahead):
                continue
            if event.id in seen_ids:
                continue

            event.featured = event.category in {"music", "sport"}
            events.append(event)
            seen_ids.add(event.id)
            break

    events.sort(key=lambda event: event.start)
    return events[:24]
