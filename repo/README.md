# Events Near You

Find events nær dig med et simpelt overblik over i dag og de næste dage. Appen er bygget Aalborg-first og er inspireret af [motivu.dk](https://motivu.dk), [MigogAalborg](https://migogaalborg.dk/kalender/) og de lokale Migog-byportaler i København, Aarhus og Odense.

## Datakilder (Aalborg)

Appen samler events fra flere steder:

| Kilde | Type | Status |
|-------|------|--------|
| **MigogAalborg** | Aggregator-kalender | ✅ Live scraping |
| **MigogKBH / Aarhus / Odense** | Aggregator-kalendere | ✅ Live scraping |
| **Motivu** | Landsdækkende aktivitetskalender | ✅ Live scraping |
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

Hvis du vil være sikker på at se demo-events lokalt, så brug:

```bash
INCLUDE_MOCK=true ./start.sh
```

## Hvad appen gør nu

- Viser et hurtigt dags-overblik
- Filtrerer efter kategori som sport, musik og krea
- Giver søgning på titel, venue og beskrivelse
- Grupperer kommende events efter dato
- Viser live-kilder i Aalborg, København, Aarhus og Odense
- Kan foreslå den nærmeste by via browserens placering
- Bruger også Motivu som landsdækkende kilde til aktiviteter i flere byer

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
    migog.py         # MigogKBH, MigogAarhus og MigogOdense
    motivu.py        # Motivu kommune-aktiviteter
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

1. Tilføj flere live-kilder uden for Aalborg
2. Hent by automatisk via geolocation
3. Tilføj kalender-visning for uge og måned
4. Gør Instagram-kilder mere automatiske

## Deploy på Render

Repoet indeholder en `render.yaml`, så Render kan bruge samme opsætning hver gang:

- Build: `pip install -r requirements.txt`
- Start: `uvicorn backend.main:app --host 0.0.0.0 --port $PORT`

Husk at sætte `INCLUDE_MOCK=true` lokalt, hvis du vil se demo-events oven i de rigtige kilder.
