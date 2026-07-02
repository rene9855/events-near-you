"""Scrape activity pages from Motivu by municipality."""

from __future__ import annotations

import re
from datetime import date, datetime, time, timedelta
from typing import List, Optional

import httpx
from bs4 import BeautifulSoup

from backend.models import Event, EventCategory
from backend.scrapers.base import DEFAULT_HEADERS, slugify, within_window

CITY_SLUGS = {
    "aalborg": "aalborg",
    "aarhus": "aarhus",
    "odense": "odense",
    "københavn": "koebenhavn",
    "koebenhavn": "koebenhavn",
    "copenhagen": "koebenhavn",
}

WEEKDAY_MAP = {
    "mandag": 0,
    "tirsdag": 1,
    "onsdag": 2,
    "torsdag": 3,
    "fredag": 4,
    "lørdag": 5,
    "lordag": 5,
    "søndag": 6,
    "sondag": 6,
}

TIME_PATTERN = re.compile(r"kl\.?\s*(\d{1,2})(?:[:.](\d{2}))?", re.I)
WEEKDAY_PATTERN = re.compile(
    r"\b(mandag|tirsdag|onsdag|torsdag|fredag|lørdag|lordag|søndag|sondag)\w*\b",
    re.I,
)
AVAILABLE_PATTERN = re.compile(r"(\d+)\s+ledige\s+pladser", re.I)
AGE_PATTERN = re.compile(r"\b(?:\d{1,2}(?:-\d{1,2})?\+?\s*årige?)\b", re.I)
DATE_PATTERN = re.compile(
    r"(\d{1,2})\.\s*(jan|feb|mar|apr|maj|jun|jul|aug|sep|okt|nov|dec)\.?(?:\s*,?\s*kl\.?\s*(\d{1,2})[:.](\d{2}))?",
    re.I,
)

SPORT_KEYWORDS = (
    "fodbold",
    "basketball",
    "badminton",
    "håndbold",
    "haandbold",
    "floorball",
    "svøm",
    "svoem",
    "atletik",
    "løb",
    "loeb",
    "rugby",
    "karate",
    "taekwondo",
    "judo",
    "boks",
    "fitness",
    "styrketræ",
    "styrketra",
    "tennis",
    "volleyball",
    "cricket",
    "baseball",
    "skyd",
    "golf",
    "surf",
    "kajak",
    "cykle",
    "cycling",
    "spin",
)

CREATIVE_KEYWORDS = (
    "keramik",
    "kreativ",
    "maling",
    "kunst",
    "tegne",
    "foto",
    "dans",
    "musik",
    "kor",
    "sang",
    "rollespil",
    "brætspil",
    "braetspil",
    "strik",
    "hæk",
    "haek",
)

FOOD_KEYWORDS = ("madlav", "bagning", "smagning", "kok", "cafe", "kaffe", "vin", "ølbryg")
FAMILY_KEYWORDS = ("børn", "boern", "familie", "junior", "kids", "ung")
CULTURE_KEYWORDS = ("foredrag", "læring", "laering", "kultur", "teater", "museum", "quiz")


def _slug_for_city(city: str) -> Optional[str]:
    return CITY_SLUGS.get(city.strip().lower())


def _classify_category(text: str) -> EventCategory:
    lowered = text.lower()
    if any(keyword in lowered for keyword in SPORT_KEYWORDS):
        return "sport"
    if any(keyword in lowered for keyword in CREATIVE_KEYWORDS):
        return "creative"
    if any(keyword in lowered for keyword in FOOD_KEYWORDS):
        return "food"
    if any(keyword in lowered for keyword in FAMILY_KEYWORDS):
        return "family"
    if any(keyword in lowered for keyword in CULTURE_KEYWORDS):
        return "culture"
    return "other"


def _parse_time(text: str) -> time:
    match = TIME_PATTERN.search(text)
    if not match:
        return time(18, 0)

    hour = int(match.group(1))
    minute = int(match.group(2) or 0)
    return time(hour=hour, minute=minute)


def _parse_explicit_date(text: str) -> Optional[datetime]:
    match = DATE_PATTERN.search(text)
    if not match:
        return None

    day = int(match.group(1))
    month_slug = match.group(2).lower()[:3]
    month_map = {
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
    month = month_map.get(month_slug)
    if not month:
        return None

    hour = int(match.group(3) or 18)
    minute = int(match.group(4) or 0)
    year = date.today().year
    candidate = datetime(year, month, day, hour, minute)
    if candidate.date() < date.today() - timedelta(days=30):
        candidate = datetime(year + 1, month, day, hour, minute)
    return candidate


def _parse_next_weekday(text: str) -> Optional[datetime]:
    weekday_match = WEEKDAY_PATTERN.search(text)
    if not weekday_match:
        return None

    weekday_name = weekday_match.group(1).lower()
    weekday = WEEKDAY_MAP.get(weekday_name)
    if weekday is None:
        return None

    desired_time = _parse_time(text)
    today = date.today()
    today_weekday = today.weekday()
    days_ahead = (weekday - today_weekday) % 7

    candidate = datetime.combine(today + timedelta(days=days_ahead), desired_time)
    if candidate <= datetime.now():
        candidate += timedelta(days=7)
    return candidate


def _parse_start_datetime(text: str) -> Optional[datetime]:
    explicit_date = _parse_explicit_date(text)
    if explicit_date:
        return explicit_date
    return _parse_next_weekday(text)


def _build_description(text: str, availability: Optional[str], age_text: Optional[str]) -> Optional[str]:
    parts = []
    if availability:
        parts.append(availability)
    if age_text:
        parts.append(age_text)
    if not parts:
        return None
    return " · ".join(parts)


async def fetch_motivu_events(city: str, days_ahead: int = 60) -> List[Event]:
    slug = _slug_for_city(city)
    if not slug:
        return []

    url = f"https://motivu.dk/{slug}"

    async with httpx.AsyncClient(
        headers=DEFAULT_HEADERS,
        timeout=20.0,
        follow_redirects=True,
    ) as client:
        response = await client.get(url)
        if response.status_code != 200:
            return []

    soup = BeautifulSoup(response.text, "html.parser")
    cards = soup.select('a[href*="/klubber/"][href*="/traeninger/"]')

    events: List[Event] = []
    seen: set[str] = set()

    for card in cards:
        href = card.get("href") or ""
        if not href or href in seen:
            continue
        seen.add(href)

        title_element = card.find("h3")
        title = title_element.get_text(" ", strip=True) if title_element else card.get_text(" ", strip=True)
        text = card.get_text(" ", strip=True)
        if not title:
            continue

        provider = None
        paragraphs = [node.get_text(" ", strip=True) for node in card.find_all("p")]
        if len(paragraphs) >= 2:
            provider = paragraphs[1]
        elif paragraphs:
            provider = paragraphs[0]

        schedule_text = " ".join(paragraphs) or text
        start = _parse_start_datetime(schedule_text)
        if not start or not within_window(start, days_ahead):
            continue

        availability_match = AVAILABLE_PATTERN.search(text)
        availability = availability_match.group(0) if availability_match else None
        age_match = AGE_PATTERN.search(text)
        age_text = age_match.group(0) if age_match else None

        category = _classify_category(f"{title} {provider or ''} {text}")
        event_id = slugify(f"motivu-{city}-{title}-{start.isoformat()}-{provider or 'motivu'}")

        events.append(
            Event(
                id=event_id,
                title=title,
                description=_build_description(text, availability, age_text),
                category=category,
                start=start,
                end=start + timedelta(hours=1),
                venue=provider or f"Motivu · {city}",
                city=city,
                address=None,
                image_url=None,
                price=None,
                url=href,
                source="motivu",
                featured=category == "sport",
            )
        )

    events.sort(key=lambda event: event.start)
    return events[:40]
