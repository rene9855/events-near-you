import os
from datetime import datetime, timedelta
from typing import Dict, List, Optional

import httpx

from backend.models import Event, EventCategory

TICKETMASTER_CATEGORY_MAP: Dict[str, EventCategory] = {
    "Music": "music",
    "Sports": "sport",
    "Arts & Theatre": "culture",
    "Film": "culture",
    "Miscellaneous": "other",
    "Family": "family",
}


def _map_ticketmaster_event(item: dict) -> Optional[Event]:
    dates = item.get("dates", {}).get("start", {})
    local_date = dates.get("localDate")
    local_time = dates.get("localTime", "19:00:00")
    if not local_date:
        return None

    start = datetime.fromisoformat(f"{local_date}T{local_time[:8]}")
    venue = item.get("_embedded", {}).get("venues", [{}])[0]
    classifications = item.get("classifications", [])
    segment = (
        classifications[0].get("segment", {}).get("name", "Miscellaneous")
        if classifications
        else "Miscellaneous"
    )
    category = TICKETMASTER_CATEGORY_MAP.get(segment, "other")

    images = item.get("images", [])
    image_url = None
    if images:
        image_url = max(images, key=lambda img: img.get("width", 0)).get("url")

    price_ranges = item.get("priceRanges", [])
    price = None
    if price_ranges:
        pr = price_ranges[0]
        currency = pr.get("currency", "DKK")
        min_price = pr.get("min")
        if min_price is not None:
            price = f"Fra {int(min_price)} {currency}"

    return Event(
        id=f"tm-{item.get('id', '')}",
        title=item.get("name", "Ukendt event"),
        description=None,
        category=category,
        start=start,
        end=None,
        venue=venue.get("name", "Ukendt venue"),
        city=venue.get("city", {}).get("name", ""),
        address=_format_address(venue),
        image_url=image_url,
        price=price,
        url=item.get("url"),
        source="ticketmaster",
        featured=False,
    )


def _format_address(venue: dict) -> Optional[str]:
    line = venue.get("address", {}).get("line1")
    postal = venue.get("postalCode")
    city = venue.get("city", {}).get("name")
    parts = [p for p in [line, f"{postal} {city}".strip() if postal or city else None] if p]
    return ", ".join(parts) if parts else None


async def fetch_ticketmaster_events(city: str, days_ahead: int = 14) -> List[Event]:
    api_key = os.getenv("TICKETMASTER_API_KEY", "").strip()
    if not api_key:
        return []

    start = datetime.now()
    end = start + timedelta(days=days_ahead)
    params = {
        "apikey": api_key,
        "city": city,
        "countryCode": "DK",
        "size": 50,
        "sort": "date,asc",
        "startDateTime": start.strftime("%Y-%m-%dT00:00:00Z"),
        "endDateTime": end.strftime("%Y-%m-%dT23:59:59Z"),
    }

    async with httpx.AsyncClient(timeout=15.0) as client:
        response = await client.get(
            "https://app.ticketmaster.com/discovery/v2/events.json",
            params=params,
        )
        if response.status_code != 200:
            return []

        payload = response.json()
        embedded = payload.get("_embedded", {})
        items = embedded.get("events", [])
        events: List[Event] = []
        for item in items:
            mapped = _map_ticketmaster_event(item)
            if mapped:
                events.append(mapped)
        return events
