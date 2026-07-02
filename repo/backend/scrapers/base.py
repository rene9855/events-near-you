"""Shared helpers for event scrapers."""

from __future__ import annotations

import hashlib
import html
import json
import re
from datetime import date, datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple

import httpx

from backend.models import Event, EventCategory

USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
)

DEFAULT_HEADERS = {"User-Agent": USER_AGENT, "Accept-Language": "da,en;q=0.9"}

MONTH_MAP = {
    "jan": 1,
    "feb": 2,
    "mar": 3,
    "apr": 4,
    "maj": 5,
    "jun": 6,
    "jul": 7,
    "aug": 8,
    "sep": 9,
    "okt": 10,
    "nov": 11,
    "dec": 12,
}

CATEGORY_SLUG_MAP: Dict[str, EventCategory] = {
    "koncert": "music",
    "koncerter": "music",
    "musik": "music",
    "jazz": "music",
    "klassisk-musik": "music",
    "musical": "music",
    "opera": "music",
    "open-mic": "music",
    "sport": "sport",
    "loeb": "sport",
    "comedy": "comedy",
    "stand-up": "comedy",
    "satire": "comedy",
    "kultur": "culture",
    "kunst": "culture",
    "teater": "culture",
    "film": "culture",
    "museum": "culture",
    "udstilling": "culture",
    "foredrag": "culture",
    "festival": "culture",
    "show": "culture",
    "revy": "culture",
    "mad": "food",
    "mad-i-byen": "food",
    "smagninger": "food",
    "cafe": "food",
    "drinks": "food",
    "marked": "food",
    "boern": "family",
    "boern-familie": "family",
    "familieforestilling": "family",
    "workshop": "creative",
    "kursus": "creative",
    "strik-haekling": "creative",
    "design": "creative",
}


def strip_html(value: Optional[str]) -> str:
    if not value:
        return ""
    return re.sub(r"<[^>]+>", " ", value).strip()


def slugify(value: str) -> str:
    digest = hashlib.md5(value.encode("utf-8")).hexdigest()[:10]
    cleaned = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return cleaned[:40] or digest


def map_category_slug(slug: Optional[str], fallback: EventCategory = "other") -> EventCategory:
    if not slug:
        return fallback
    return CATEGORY_SLUG_MAP.get(slug.lower(), fallback)


def map_category_label(label: Optional[str], fallback: EventCategory = "other") -> EventCategory:
    if not label:
        return fallback
    normalized = label.strip().lower()
    label_map = {
        "music": "music",
        "musik": "music",
        "koncert": "music",
        "sport": "sport",
        "comedy": "comedy",
        "kultur": "culture",
        "culture": "culture",
        "mad & drikke": "food",
        "mad": "food",
        "familie": "family",
        "børn/familie": "family",
        "kreativt": "creative",
        "creative": "creative",
    }
    return label_map.get(normalized, fallback)


def parse_danish_date(text: str, default_time: str = "19:00") -> Optional[datetime]:
    """Parse common Danish date formats from scraped text."""
    text = text.strip()
    patterns = [
        (r"(\d{1,2})\.(\d{1,2})\.(\d{4})(?:\s+kl\.?\s*(\d{1,2})[:\.](\d{2}))?", "%d.%m.%Y"),
        (r"(\d{1,2})\.\s*(\w+)\.?(?:\s*,?\s*kl\.?\s*(\d{1,2})[:\.](\d{2}))?", "dmy_text"),
        (r"(\d{4})-(\d{2})-(\d{2})(?:[ T](\d{2}):(\d{2}))?", "%Y-%m-%d"),
    ]

    match = re.search(patterns[0][0], text, re.I)
    if match:
        day, month, year = int(match.group(1)), int(match.group(2)), int(match.group(3))
        hour = int(match.group(4) or default_time.split(":")[0])
        minute = int(match.group(5) or default_time.split(":")[1])
        return datetime(year, month, day, hour, minute)

    match = re.search(patterns[1][0], text, re.I)
    if match:
        day = int(match.group(1))
        month_name = match.group(2).lower()[:3]
        month = MONTH_MAP.get(month_name)
        if not month:
            return None
        hour = int(match.group(3) or default_time.split(":")[0])
        minute = int(match.group(4) or default_time.split(":")[1])
        year = date.today().year
        candidate = datetime(year, month, day, hour, minute)
        if candidate.date() < date.today() - timedelta(days=30):
            candidate = datetime(year + 1, month, day, hour, minute)
        return candidate

    match = re.search(patterns[2][0], text)
    if match:
        year, month, day = int(match.group(1)), int(match.group(2)), int(match.group(3))
        hour = int(match.group(4) or default_time.split(":")[0])
        minute = int(match.group(5) or default_time.split(":")[1])
        return datetime(year, month, day, hour, minute)

    return None


def parse_iso_datetime(value: Optional[str]) -> Optional[datetime]:
    if not value:
        return None
    cleaned = value.replace(" ", "T").replace("Z", "+00:00")
    try:
        return datetime.fromisoformat(cleaned[:19])
    except ValueError:
        return None


def extract_json_ld_events(html: str) -> List[dict]:
    blocks = re.findall(
        r'<script type="application/ld\+json"[^>]*>(.*?)</script>',
        html,
        re.S,
    )
    events: List[dict] = []
    for block in blocks:
        try:
            data = json.loads(block)
        except json.JSONDecodeError:
            continue
        graph = data.get("@graph", [data])
        if not isinstance(graph, list):
            graph = [graph]
        for node in graph:
            if isinstance(node, dict) and node.get("@type") == "Event":
                events.append(node)
    return events


def extract_migogaal_categories(html: str) -> List[str]:
    match = re.search(r'"migogaal_categories"\s*:\s*(\[[^\]]*\])', html)
    if not match:
        return []
    try:
        return json.loads(match.group(1))
    except json.JSONDecodeError:
        return []


def event_from_json_ld(
    node: dict,
    *,
    source: str,
    city: str,
    url: Optional[str] = None,
    category: Optional[EventCategory] = None,
) -> Optional[Event]:
    title = html.unescape(node.get("name") or "")
    start = parse_iso_datetime(node.get("startDate"))
    if not title or not start:
        return None

    end = parse_iso_datetime(node.get("endDate"))
    location = node.get("location") or {}
    venue = location.get("name") if isinstance(location, dict) else str(location or "Ukendt sted")
    address = None
    if isinstance(location, dict) and isinstance(location.get("address"), dict):
        addr = location["address"]
        address = ", ".join(
            p
            for p in [
                addr.get("streetAddress"),
                " ".join(filter(None, [addr.get("postalCode"), addr.get("addressLocality")])),
            ]
            if p
        )

    offers = node.get("offers") or {}
    if isinstance(offers, list):
        offers = offers[0] if offers else {}
    price = None
    if isinstance(offers, dict):
        if offers.get("price"):
            currency = offers.get("priceCurrency", "DKK")
            price = f"Fra {offers['price']} {currency}"
        url = url or offers.get("url")

    event_id = slugify(f"{source}-{title}-{start.isoformat()}-{venue}")

    return Event(
        id=event_id,
        title=title,
        description=html.unescape(node.get("description") or "") or None,
        category=category or "other",
        start=start,
        end=end,
        venue=venue or "Ukendt sted",
        city=city,
        address=address,
        image_url=node.get("image") if isinstance(node.get("image"), str) else None,
        price=price,
        url=url,
        source=source,
        featured=False,
    )


def within_window(start: datetime, days_ahead: int) -> bool:
    now = datetime.now()
    return now - timedelta(hours=6) <= start <= now + timedelta(days=days_ahead)


async def fetch_text(client: httpx.AsyncClient, url: str) -> str:
    response = await client.get(url)
    response.raise_for_status()
    return response.text
