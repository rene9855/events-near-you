"""Scrape events from Musikkens Hus via their public API."""

from __future__ import annotations

import json
from typing import List

import httpx

from backend.models import Event
from backend.scrapers.base import DEFAULT_HEADERS, slugify, strip_html, within_window

API_URL = (
    "https://musikkenshus.dk/dwapi/query"
    "?QueryName=All%20events&RepositoryName=Content&PageSize=500"
)
CITY = "Aalborg"
SOURCE = "musikkenshus"
VENUE = "Musikkens Hus"


async def fetch_musikkenshus_events(days_ahead: int = 60) -> List[Event]:
    async with httpx.AsyncClient(headers=DEFAULT_HEADERS, timeout=20.0) as client:
        response = await client.get(API_URL)
        response.raise_for_status()
        payload = response.json()

    events: List[Event] = []
    for item in payload.get("results", []):
        title = item.get("Event_Name") or item.get("PageMenuText")
        if not title:
            continue

        dates_raw = item.get("Event_DateJson")
        if not dates_raw:
            continue

        try:
            dates = json.loads(dates_raw)
        except json.JSONDecodeError:
            continue

        path = item.get("Event_SearchFriendlyUrl") or ""
        page_url = f"https://musikkenshus.dk{path}" if path else "https://musikkenshus.dk/kalender"
        image_path = item.get("Event_MainImage")
        image_url = f"https://musikkenshus.dk{image_path}" if image_path else None
        booking = (item.get("Event_BookingLink") or "").strip() or page_url
        description = strip_html(item.get("Event_ShortDescription") or item.get("Event_LongDescription"))

        price = None
        prices_raw = item.get("Event_PricesJson")
        if prices_raw:
            try:
                prices = json.loads(prices_raw)
                if prices and prices[0].get("CustomEventPriceUnitPrice"):
                    price = f"Fra {prices[0]['CustomEventPriceUnitPrice']} kr."
            except json.JSONDecodeError:
                pass

        age_group = item.get("Event_AgeGroup")
        category = "family" if age_group and "0-3" in age_group else "music"

        for entry in dates:
            start_raw = entry.get("CustomEventDate")
            if not start_raw:
                continue
            start = _parse_api_datetime(start_raw)
            if not start or not within_window(start, days_ahead):
                continue

            ticket_link = (entry.get("CustomTicketLink") or "").strip() or booking
            event_id = slugify(f"{SOURCE}-{title}-{start.isoformat()}")

            events.append(
                Event(
                    id=event_id,
                    title=title,
                    description=description or None,
                    category=category,
                    start=start,
                    end=None,
                    venue=VENUE,
                    city=CITY,
                    address="Musikkens Plads 1, 9000 Aalborg",
                    image_url=image_url,
                    price=price,
                    url=ticket_link or page_url,
                    source=SOURCE,
                    featured=False,
                )
            )

    return events


def _parse_api_datetime(value: str):
    from backend.scrapers.base import parse_iso_datetime

    return parse_iso_datetime(value)
