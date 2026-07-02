from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, Field

EventCategory = Literal[
    "music",
    "sport",
    "comedy",
    "culture",
    "food",
    "family",
    "creative",
    "other",
]

CATEGORY_LABELS: dict[EventCategory, str] = {
    "music": "Musik",
    "sport": "Sport",
    "comedy": "Comedy",
    "culture": "Kultur",
    "food": "Mad & drikke",
    "family": "Familie",
    "creative": "Kreativt",
    "other": "Andet",
}


class Event(BaseModel):
    id: str
    title: str
    description: Optional[str] = None
    category: EventCategory
    start: datetime
    end: Optional[datetime] = None
    venue: str
    city: str
    address: Optional[str] = None
    image_url: Optional[str] = None
    price: Optional[str] = None
    url: Optional[str] = None
    source: str = "mock"
    featured: bool = False


class EventsResponse(BaseModel):
    city: str
    date: Optional[str] = None
    category: Optional[str] = None
    search: Optional[str] = None
    total: int
    events: List[Event]


class CategoriesResponse(BaseModel):
    categories: List[dict] = Field(
        default_factory=lambda: [
            {"id": key, "label": label} for key, label in CATEGORY_LABELS.items()
        ]
    )
