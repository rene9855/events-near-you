"""Orchestrates all event sources with caching."""

from __future__ import annotations

import asyncio
import os
import time
from typing import Dict, List, Optional, Tuple

from backend.models import Event
from backend.scrapers.huset import fetch_huset_events
from backend.scrapers.ligeher import fetch_ligeher_events
from backend.scrapers.migogaalborg import fetch_migogaalborg_events
from backend.scrapers.migog import fetch_migog_events
from backend.scrapers.motivu import fetch_motivu_events
from backend.scrapers.minbymedia import fetch_minbymedia_events
from backend.scrapers.musikkenshus import fetch_musikkenshus_events
from backend.scrapers.skraaen import fetch_skraaen_events
from backend.scrapers.social import fetch_social_events, list_configured_sources
from backend.services.mock_data import load_mock_events
from backend.services.ticketmaster import fetch_ticketmaster_events

CACHE_TTL_SECONDS = int(os.getenv("SCRAPER_CACHE_TTL", "1800"))
_cache: Dict[str, Tuple[float, List[Event]]] = {}


def get_source_catalog() -> List[dict]:
    return list_configured_sources()


async def fetch_all_scraped_events(city: str, days_ahead: int = 60) -> List[Event]:
    cache_key = f"{city.lower()}:{days_ahead}"
    now = time.time()
    cached = _cache.get(cache_key)
    if cached and now - cached[0] < CACHE_TTL_SECONDS:
        return cached[1]

    tasks = [
        fetch_migog_events(city, days_ahead),
        fetch_motivu_events(city, days_ahead),
        fetch_ticketmaster_events(city, days_ahead=days_ahead),
    ]

    if city.lower() == "aalborg":
        tasks = [
            fetch_migogaalborg_events(days_ahead),
            fetch_musikkenshus_events(days_ahead),
            fetch_huset_events(days_ahead),
            fetch_skraaen_events(days_ahead),
            fetch_ligeher_events(days_ahead),
            fetch_minbymedia_events(days_ahead),
            fetch_social_events(city, days_ahead),
            *tasks,
        ]

    results = await asyncio.gather(*tasks, return_exceptions=True)
    events: List[Event] = []

    for result in results:
        if isinstance(result, Exception):
            print(f"Scraper fejl: {result}")
            continue
        events.extend(result)

    _cache[cache_key] = (now, events)
    return events


async def fetch_events_for_city(
    city: str,
    category: Optional[str] = None,
    search: Optional[str] = None,
    on_date=None,
    days_ahead: int = 60,
) -> List[Event]:
    include_mock = os.getenv("INCLUDE_MOCK", "false").lower() == "true"

    scraped = await fetch_all_scraped_events(city, days_ahead=days_ahead)
    merged = list(scraped)

    if include_mock or (city.lower() != "aalborg" and not merged):
        merged.extend(load_mock_events(city))

    if category and category != "all":
        merged = [event for event in merged if event.category == category]

    if search:
        merged = [event for event in merged if _matches_search(event, search)]

    if on_date:
        merged = [event for event in merged if event.start.date() == on_date]

    merged.sort(key=lambda event: event.start)
    return _dedupe_events(merged)


def _dedupe_events(events: List[Event]) -> List[Event]:
    seen = set()
    unique: List[Event] = []
    for event in events:
        key = f"{event.title.lower()}|{event.start.date().isoformat()}|{event.venue.lower()}"
        if key in seen:
            continue
        seen.add(key)
        unique.append(event)
    return unique


def _matches_search(event: Event, search: Optional[str]) -> bool:
    if not search:
        return True

    query = search.strip().lower()
    if not query:
        return True

    haystack = " ".join(
        [
            event.title,
            event.description or "",
            event.venue,
            event.city,
            event.address or "",
            event.source,
            event.category,
        ]
    ).lower()
    return query in haystack
