"""Scrape events from MigogAalborg's Aalborg calendar."""

from __future__ import annotations

import asyncio
import re
from typing import List, Optional, Set

import httpx

from backend.models import Event
from backend.scrapers.base import (
    DEFAULT_HEADERS,
    event_from_json_ld,
    extract_json_ld_events,
    extract_migogaal_categories,
    map_category_label,
    within_window,
)

BASE_URL = "https://migogaalborg.dk/kalender/"
CITY = "Aalborg"
SOURCE = "migogaalborg"
MAX_PAGES = 20
CONCURRENCY = 6


async def _discover_event_urls(client: httpx.AsyncClient) -> List[str]:
    found: Set[str] = set()
    pattern = re.compile(r"https://migogaalborg\.dk/kalender/begivenhed/[^\"'\s]+/?")

    for page in range(1, MAX_PAGES + 1):
        response = await client.get(
            BASE_URL,
            params={"pagenum": page, "search": "", "category": ""},
        )
        response.raise_for_status()
        urls = set(pattern.findall(response.text))
        new_urls = urls - found
        found.update(urls)
        if not new_urls and page > 2:
            break

    return sorted(found)


async def _fetch_event(client: httpx.AsyncClient, url: str, days_ahead: int) -> Optional[Event]:
    response = await client.get(url)
    response.raise_for_status()
    html = response.text

    json_events = extract_json_ld_events(html)
    if not json_events:
        return None

    labels = extract_migogaal_categories(html)
    category = map_category_label(labels[0] if labels else None)

    event = event_from_json_ld(
        json_events[0],
        source=SOURCE,
        city=CITY,
        url=url,
        category=category,
    )
    if event and within_window(event.start, days_ahead):
        return event
    return None


async def fetch_migogaalborg_events(days_ahead: int = 60) -> List[Event]:
    async with httpx.AsyncClient(
        headers=DEFAULT_HEADERS,
        timeout=20.0,
        follow_redirects=True,
    ) as client:
        urls = await _discover_event_urls(client)
        semaphore = asyncio.Semaphore(CONCURRENCY)

        async def guarded_fetch(url: str) -> Optional[Event]:
            async with semaphore:
                try:
                    return await _fetch_event(client, url, days_ahead)
                except httpx.HTTPError:
                    return None

        results = await asyncio.gather(*(guarded_fetch(url) for url in urls))
        return [event for event in results if event is not None]
