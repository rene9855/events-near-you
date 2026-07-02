"""Social and community event sources (Instagram, manual curation)."""

from __future__ import annotations

import json
import os
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

import httpx
import yaml

from backend.models import Event, EventCategory
from backend.scrapers.base import (
    DEFAULT_HEADERS,
    parse_danish_date,
    slugify,
    strip_html,
    within_window,
)

CONFIG_PATH = Path(__file__).resolve().parent.parent / "config" / "sources.yaml"
COMMUNITY_PATH = Path(__file__).resolve().parent.parent / "data" / "community_events.json"

EVENT_KEYWORDS = re.compile(
    r"\b(event|events|arrangement|koncert|workshop|marked|quiz|banko|"
    r"stand[\s-]?up|forestilling|åbning|smagning|krea|live|fest|quiz)\b",
    re.I,
)

DATE_PATTERNS = [
    re.compile(r"\b(\d{1,2})\.(\d{1,2})\.(\d{4})\b"),
    re.compile(r"\b(\d{1,2})\.\s*(jan|feb|mar|apr|maj|jun|jul|aug|sep|okt|nov|dec)\.?\b", re.I),
    re.compile(r"\b(i dag|idag|i morgen|imorgen|på lørdag|på fredag)\b", re.I),
]


def load_sources_config() -> dict:
    if not CONFIG_PATH.exists():
        return {"city": "Aalborg", "instagram": [], "websites": [], "venues": []}
    return yaml.safe_load(CONFIG_PATH.read_text(encoding="utf-8")) or {}


def load_community_events() -> List[Event]:
    if not COMMUNITY_PATH.exists():
        return []

    raw = json.loads(COMMUNITY_PATH.read_text(encoding="utf-8"))
    events: List[Event] = []
    for item in raw:
        start = datetime.fromisoformat(item["start"])
        end = datetime.fromisoformat(item["end"]) if item.get("end") else None
        events.append(
            Event(
                id=item["id"],
                title=item["title"],
                description=item.get("description"),
                category=item.get("category", "other"),
                start=start,
                end=end,
                venue=item.get("venue", "Ukendt sted"),
                city=item.get("city", "Aalborg"),
                address=item.get("address"),
                image_url=item.get("image_url"),
                price=item.get("price"),
                url=item.get("url"),
                source=item.get("source", "community"),
                featured=item.get("featured", False),
            )
        )
    return events


def _looks_like_event(text: str) -> bool:
    if not text or len(text) < 20:
        return False
    if not EVENT_KEYWORDS.search(text):
        return False
    return any(pattern.search(text) for pattern in DATE_PATTERNS)


def _extract_date_from_caption(caption: str) -> Optional[datetime]:
    relative = {
        "i dag": 0,
        "idag": 0,
        "i morgen": 1,
        "imorgen": 1,
    }
    lowered = caption.lower()
    for phrase, offset in relative.items():
        if phrase in lowered:
            from datetime import date, timedelta

            base = date.today() + timedelta(days=offset)
            return datetime.combine(base, datetime.strptime("18:00", "%H:%M").time())

    return parse_danish_date(caption)


def _event_from_caption(
    caption: str,
    *,
    source: str,
    name: str,
    city: str,
    category: EventCategory,
    url: str,
    image_url: Optional[str] = None,
) -> Optional[Event]:
    if not _looks_like_event(caption):
        return None

    start = _extract_date_from_caption(caption)
    if not start:
        return None

    title = caption.strip().split("\n")[0][:120]
    event_id = slugify(f"{source}-{title}-{start.isoformat()}")

    return Event(
        id=event_id,
        title=title,
        description=caption[:280],
        category=category,
        start=start,
        end=None,
        venue=name,
        city=city,
        address=None,
        image_url=image_url,
        price=None,
        url=url,
        source=source,
        featured=False,
    )


async def _fetch_instagram_via_graph(
    account_id: str,
    name: str,
    category: EventCategory,
    city: str,
    days_ahead: int,
) -> List[Event]:
    token = os.getenv("INSTAGRAM_ACCESS_TOKEN", "").strip()
    if not token:
        return []

    params = {
        "fields": "caption,timestamp,permalink,media_url,media_type",
        "access_token": token,
        "limit": 25,
    }
    url = f"https://graph.facebook.com/v19.0/{account_id}/media"

    async with httpx.AsyncClient(timeout=20.0) as client:
        response = await client.get(url, params=params)
        if response.status_code != 200:
            return []
        payload = response.json()

    events: List[Event] = []
    for item in payload.get("data", []):
        caption = item.get("caption") or ""
        timestamp = item.get("timestamp")
        permalink = item.get("permalink") or f"https://instagram.com/{account_id}"
        image_url = item.get("media_url")

        event = _event_from_caption(
            caption,
            source="instagram",
            name=name,
            city=city,
            category=category,
            url=permalink,
            image_url=image_url,
        )
        if event and within_window(event.start, days_ahead):
            events.append(event)
        elif caption and timestamp and _looks_like_event(caption):
            # Fallback: use post timestamp if caption mentions event but date parse failed
            start = datetime.fromisoformat(timestamp.replace("Z", "+00:00")).replace(tzinfo=None)
            if within_window(start, days_ahead):
                events.append(
                    Event(
                        id=slugify(f"instagram-{name}-{start.isoformat()}"),
                        title=caption.split("\n")[0][:120],
                        description=caption[:280],
                        category=category,
                        start=start,
                        end=None,
                        venue=name,
                        city=city,
                        address=None,
                        image_url=image_url,
                        price=None,
                        url=permalink,
                        source="instagram",
                        featured=False,
                    )
                )

    return events


async def _fetch_website_events(
    source_name: str,
    website_url: str,
    category: EventCategory,
    city: str,
    days_ahead: int,
) -> List[Event]:
    """Lightweight website scan for event-like blocks with dates."""
    async with httpx.AsyncClient(
        headers=DEFAULT_HEADERS,
        timeout=20.0,
        follow_redirects=True,
    ) as client:
        try:
            response = await client.get(website_url)
            response.raise_for_status()
        except httpx.HTTPError:
            return []

    text = strip_html(response.text)
    chunks = re.split(r"\n{2,}|\.\s+", text)
    events: List[Event] = []

    for chunk in chunks:
        chunk = chunk.strip()
        if len(chunk) < 25 or len(chunk) > 400:
            continue
        if not _looks_like_event(chunk):
            continue

        start = _extract_date_from_caption(chunk)
        if not start or not within_window(start, days_ahead):
            continue

        title = chunk.split(".")[0][:120]
        event_id = slugify(f"website-{source_name}-{title}-{start.isoformat()}")
        if any(e.id == event_id for e in events):
            continue

        events.append(
            Event(
                id=event_id,
                title=title,
                description=chunk[:240],
                category=category,
                start=start,
                end=None,
                venue=source_name,
                city=city,
                address=None,
                image_url=None,
                price=None,
                url=website_url,
                source="website",
                featured=False,
            )
        )

    return events[:10]


async def fetch_social_events(city: str = "Aalborg", days_ahead: int = 60) -> List[Event]:
    config = load_sources_config()
    if config.get("city", "Aalborg").lower() != city.lower():
        return []

    events: List[Event] = []
    events.extend(load_community_events())

    for entry in config.get("instagram", []):
        name = entry.get("name") or entry.get("username")
        category = entry.get("category", "other")
        account_id = entry.get("instagram_id")
        username = entry.get("username")

        if account_id:
            events.extend(
                await _fetch_instagram_via_graph(
                    account_id=account_id,
                    name=name,
                    category=category,
                    city=city,
                    days_ahead=days_ahead,
                )
            )

        website_url = entry.get("website_url")
        if website_url:
            # Dedicated scrapers handle major venues; skip duplicates here
            if any(domain in website_url for domain in ["musikkenshus.dk", "huset.dk", "skraaen.dk", "migogaalborg.dk"]):
                continue
            events.extend(
                await _fetch_website_events(
                    source_name=name,
                    website_url=website_url,
                    category=category,
                    city=city,
                    days_ahead=days_ahead,
                )
            )

        if username and not account_id:
            # Placeholder profile link — useful until Graph API is configured
            _ = username

    return events


def list_configured_sources() -> List[Dict[str, Any]]:
    config = load_sources_config()
    sources: List[Dict[str, Any]] = [
        {"id": "migogaalborg", "name": "MigogAalborg", "type": "aggregator", "city": "Aalborg"},
        {"id": "migogkbh", "name": "MigogKBH", "type": "aggregator", "city": "København"},
        {"id": "migogaarhus", "name": "MigogAarhus", "type": "aggregator", "city": "Aarhus"},
        {"id": "migogodense", "name": "MigogOdense", "type": "aggregator", "city": "Odense"},
        {"id": "motivu", "name": "Motivu", "type": "nationwide", "city": "Danmark"},
        {"id": "musikkenshus", "name": "Musikkens Hus", "type": "venue", "city": "Aalborg"},
        {"id": "huset", "name": "Huset", "type": "venue", "city": "Aalborg"},
        {"id": "skraaen", "name": "Skråen", "type": "venue", "city": "Aalborg"},
        {"id": "ticketmaster", "name": "Ticketmaster", "type": "api", "city": "Danmark"},
        {"id": "instagram", "name": "Instagram (butikker)", "type": "social", "city": "Aalborg"},
        {"id": "community", "name": "Manuelt tilføjede", "type": "community", "city": "Aalborg"},
    ]

    for entry in config.get("instagram", []):
        sources.append(
            {
                "id": f"instagram-{entry.get('username')}",
                "name": entry.get("name") or entry.get("username"),
                "type": "instagram",
                "city": config.get("city", "Aalborg"),
                "username": entry.get("username"),
                "has_api": bool(entry.get("instagram_id")),
            }
        )

    return sources
