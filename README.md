# Events Near You

Find begivenheder nær dig — sport, musik, kultur, comedy og mere. Inspireret af [motivu.dk](https://motivu.dk) og [MigogAalborg](https://migogaalborg.dk/kalender/).

## Datakilder (Aalborg)

Appen samler events fra flere steder:

| Kilde | Type | Status |
|-------|------|--------|
| **MigogAalborg** | Aggregator-kalender | ✅ Live scraping |
| **Musikkens Hus** | Venue API | ✅ Live |
| **Huset** | Venue kalender | ✅ Live |
| **Skråen** | Venue kalender | ✅ Live |
| **Ticketmaster** | API | Valgfri (API-nøgle) |
| **Instagram** | Butikker/cafeer | Kræver Meta API |
| **Community** | Manuel kuratering | ✅ Klar |

## Kom i gang

```bash
cd ~/events-near-you
./start.sh
```

Åbn **http://127.0.0.1:8000**

## Tilføj flere Instagram-butikker

Rediger `backend/config/sources.yaml`:

```yaml
instagram:
  - username: din_butik
    name: Butikkens navn
    category: creative   # music, sport, food, osv.
    website_url: https://butik.dk/events   # valgfri fallback
    instagram_id: "123456789"              # til Graph API
```

### Instagram / Facebook (vigtigt)

De fleste små butikker poster på Instagram og Facebook. For at hente det **automatisk** skal du bruge **Meta Graph API**:

1. Opret app på [developers.facebook.com](https://developers.facebook.com/)
2. Tilknyt en Instagram **Business**- eller **Creator**-konto
3. Find `instagram_id` for profilen
4. Sæt `INSTAGRAM_ACCESS_TOKEN` i `.env`

Indtil API er sat op kan du:
- Tilføje events manuelt i `backend/data/community_events.json`
- Angive `website_url` i sources.yaml (appen scanner siden for datoer)

### Manuel event (fx fra Instagram-post)

Tilføj til `backend/data/community_events.json`:

```json
{
  "id": "community-krea-juni",
  "title": "Krea-aften i butikken",
  "description": "Kom forbi og lav keramik — ingen erfaring nødvendig.",
  "category": "creative",
  "start": "2026-06-28T17:00:00",
  "venue": "KreaLab Aalborg",
  "city": "Aalborg",
  "url": "https://instagram.com/p/xyz",
  "source": "community",
  "featured": true
}
```

## Projektstruktur

```
backend/
  scrapers/          # Henter data fra hjemmesider
    migogaalborg.py  # MigogAalborg kalender
    musikkenshus.py  # Musikkens Hus API
    huset.py         # Huset kalender
    skraaen.py       # Skråen kalender
    social.py        # Instagram + community
    registry.py      # Samler alle kilder
  config/
    sources.yaml     # Instagram-butikker og kilder
  data/
    community_events.json
frontend/            # Det du ser i browseren
```

## API

- `GET /api/events?city=Aalborg&category=music`
- `GET /api/sources` — liste over konfigurerede kilder
- `GET /api/categories`

## Næste skridt

1. Tilføj Instagram Business API-nøgle
2. Udvid `sources.yaml` med flere Aalborg-butikker
3. Tilføj flere venue-scrapers (Studenterhuset, 1000Fryd, Nordkraft)
4. Geolocation — find by automatisk
5. Kalender-visning (uge/måned)
