"""Event aggregation — delegates to scraper registry."""

from backend.scrapers.registry import fetch_events_for_city, get_source_catalog

__all__ = ["fetch_events_for_city", "get_source_catalog", "get_events"]


async def get_events(city, category=None, search=None, on_date=None, days_ahead=60):
    return await fetch_events_for_city(
        city=city,
        category=category,
        search=search,
        on_date=on_date,
        days_ahead=days_ahead,
    )
