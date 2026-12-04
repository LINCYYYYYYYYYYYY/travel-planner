# Architecture

```
browser ──> frontend (Next.js) ──/api/*──> backend (FastAPI) ──> db (PostgreSQL: api_cache)
   │                                          ├──> LocationIQ* (suggest, road distance)
   └──> OpenStreetMap tiles,                  ├──> Foursquare* (stays, sights)
        Unsplash photo URLs                   ├──> Open-Meteo (weather)
                                              ├──> Wikipedia (sight summaries, photos)
                                              ├──> Unsplash* (hero photo, missing sight photos)
                                              └──> Gemini* (trip brief, price check)

* keyed. Without its key: suggest uses built-in regions only, road distance is straight line x 1.3,
  stays and places return 502, the brief and photos come back empty.
```

## Data model

| Table | Columns |
|---|---|
| api_cache | key (pk), value (JSON), expires_at (naive UTC) |

The `users`, `trips`, `stops` and `expenses` tables from the removed login app are left as they are in existing databases. The code no longer reads or creates them.

## Guest planner (`/api/plan/*`)

No login and nothing stored. The browser keeps the plan and sends it back in full for each step.

1. **Suggest:** built-in states and regions first, then LocationIQ autocomplete, Indian places only, deduplicated by name and state. If LocationIQ fails, the regions alone; with no region match, 502.
2. **Transport:** road distance from LocationIQ directions (3.5 s timeout, else straight line x 1.3), fetched at the same time as Gemini's fare estimate. Flight, train, bus, cab and bike options are priced from per-km INR tables; each AI fare within 0.5x to 2x of the table is averaged with it.
3. **Stays:** Foursquare hotels, resorts, hostels, B&Bs, lodges, motels and vacation rentals within 8 km (three searches at once), fetched at the same time as Gemini's room-rate estimate. Foursquare's free tier has no stars or rates, so the tier comes from the name and category (resort, palace, Taj or Hilton lean premium; OYO, hostel, homestay or lodge lean budget). Foursquare failing or missing its key is a 502.
4. **Places:** Foursquare sights within 12 km (heritage, spiritual and outdoors searches at once). Hotels, restaurants, cafés and shops are dropped by category or name, and so is anything outside the radius. Scoring puts landmarks (historic, spiritual) first, then the outdoors, then family outings; chosen interests add 4 and popularity breaks ties. Each of the top 20 gets the Wikipedia page with its exact name: a page within 30 km gives the summary and photo, and a page more than 80 km away means the listing borrowed another place's name (a lake called "Pushkar" in Jaipur), so the sight is dropped. 14 are kept. Up to 6 without a photo get one from Unsplash, with credit. Weather comes from Open-Meteo at the same time.
5. **Brief:** Gemini writes an overview, best time, getting around, 5 foods and 5 tips in INR, told not to invent names or prices. Its output is validated; on any failure the brief is empty with source `none`.
6. **Hero:** the first Unsplash landscape photo for the destination, with photographer credit.
7. **Finalize:** adds up travel, stay, and food plus local travel per person per day for the chosen tier. It returns a within / tight / over budget verdict and groups nearby places into days.
8. **PDF:** the finalized plan as a ReportLab PDF, with DejaVu fonts for the ₹ sign. It includes the brief when one is sent, and stays get a short "Open in Google Maps" link.

## Rules

- Planner lookups are cached in memory (up to 300 entries, cleared when full) and in the `api_cache` table, so they survive restarts. TTLs: geocoding and road distance 7 days, stays and sights 24 hours, Wikipedia summaries 7 days, weather 3 hours, photos 7 days, brief 6 hours, price estimates 24 hours. Failures are never cached; "no such page" answers are.
- Gemini: one answer gets 15 s, including one retry after 0.8 s on 503. Any HTTP failure or timeout marks Gemini down for 75 s, and calls are skipped meanwhile. `/transport` and `/stays` wait at most 3.5 s for a price estimate. A slower answer keeps running and fills the cache for the next request, and concurrent requests for the same estimate share one call. The model comes from `GEMINI_MODEL`.
- The backend runs one worker: the memory cache, the Gemini down flag and in-flight price calls live in process memory.
- Foursquare searches request only the free default fields. Premium fields (rating, price, photos) return "no API credits remaining".
