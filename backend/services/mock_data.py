import json
from datetime import date, datetime, time, timedelta
from pathlib import Path
from typing import List, Optional

from backend.models import Event

MOCK_FILE = Path(__file__).resolve().parent.parent / "data" / "mock_events.json"


def _parse_relative_datetime(value: str, today: date) -> datetime:
    if value.startswith("TODAY "):
        hour, minute = map(int, value.replace("TODAY ", "").split(":"))
        return datetime.combine(today, time(hour, minute))
    if value.startswith("TOMORROW "):
        hour, minute = map(int, value.replace("TOMORROW ", "").split(":"))
        return datetime.combine(today + timedelta(days=1), time(hour, minute))
    if value.startswith("DAY+"):
        day_offset = int(value.split()[0].replace("DAY+", ""))
        hour, minute = map(int, value.split()[1].split(":"))
        return datetime.combine(today + timedelta(days=day_offset), time(hour, minute))
    return datetime.fromisoformat(value)


def load_mock_events(city: Optional[str] = None) -> List[Event]:
    today = date.today()
    raw = json.loads(MOCK_FILE.read_text(encoding="utf-8"))
    events: List[Event] = []

    for item in raw:
        start = _parse_relative_datetime(item["start"], today)
        end = _parse_relative_datetime(item["end"], today) if item.get("end") else None
        event = Event(
            id=item["id"],
            title=item["title"],
            description=item.get("description"),
            category=item["category"],
            start=start,
            end=end,
            venue=item["venue"],
            city=item["city"],
            address=item.get("address"),
            image_url=item.get("image_url"),
            price=item.get("price"),
            url=item.get("url"),
            source=item.get("source", "mock"),
            featured=item.get("featured", False),
        )
        if city and event.city.lower() != city.lower():
            continue
        events.append(event)

    events.sort(key=lambda e: e.start)
    return events
