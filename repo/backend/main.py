from datetime import date
from pathlib import Path

from typing import Optional

from dotenv import load_dotenv
from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from backend.models import CategoriesResponse, EventsResponse
from backend.services.events import get_events
from backend.scrapers.registry import get_source_catalog

load_dotenv()

ROOT = Path(__file__).resolve().parent.parent
FRONTEND = ROOT / "frontend"

app = FastAPI(title="Events Near You", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
async def health():
    return {"status": "ok"}


@app.get("/api/categories", response_model=CategoriesResponse)
async def categories():
    return CategoriesResponse()


@app.get("/api/sources")
async def sources():
    return {"sources": get_source_catalog()}


@app.get("/api/events", response_model=EventsResponse)
async def events(
    city: str = Query(default="Aalborg", min_length=1),
    category: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None, min_length=1, alias="q"),
    date_filter: Optional[str] = Query(default=None, alias="date"),
):
    on_date: Optional[date] = None
    if date_filter == "today":
        on_date = date.today()

    result = await get_events(
        city=city,
        category=category,
        search=search,
        on_date=on_date,
    )
    return EventsResponse(
        city=city,
        date=date_filter,
        category=category,
        search=search,
        total=len(result),
        events=result,
    )


@app.get("/")
async def index():
    return FileResponse(FRONTEND / "index.html")


app.mount("/static", StaticFiles(directory=FRONTEND), name="static")
