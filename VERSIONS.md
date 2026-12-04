# Versions

SemVer. Newest first.

## Unreleased (0.2.0)
- removed: login, saved trips, stops, expenses, share links, `/api/places` and trip weather (routers, models, schemas and tests), and the bcrypt, pyjwt and email-validator deps. The existing `users`, `trips`, `stops` and `expenses` tables and their data stay untouched. `JWT_SECRET` is no longer required.
- removed: the Overpass, OSRM and Open-Meteo geocoding fallbacks. Foursquare failing or missing its key is a 502. Suggest falls back to the built-in regions, and road distance to straight line x 1.3.
- backend: Wikipedia, weather and road distance are cached. Gemini gets one retry on 503, a 75 s down window and a 3.5 s price wait that finishes in the background.
- backend: `SightPlace.image_credit_name` and `image_credit_url` are set for Unsplash photos. Sight filtering drops hotels, restaurants and shops, anything outside the radius and borrowed names; landmarks rank first.
- backend: guided India trip planner at `/api/plan/*` with no login. It covers place suggestions, transport options priced per km, OSM stays priced per tier, sights with Wikipedia summaries, the budget check, the day-by-day plan and the PDF export in INR.
- backend: Overpass falls back to the maps.mail.ru instance when overpass-api.de is busy.
- backend image: adds `fonts-dejavu-core` and `reportlab==5.1.3`.
- backend: optional keys `LOCATIONIQ_API_KEY`, `FOURSQUARE_API_KEY`, `UNSPLASH_ACCESS_KEY`, `GEMINI_API_KEY`, plus `GEMINI_MODEL`. Suggest and road distance try LocationIQ first. Stays and sights try Foursquare first, then Overpass.
- backend: `POST /api/plan/brief` (Gemini trip brief, source `none` on failure) and `GET /api/plan/hero` (Unsplash photo and credit).
- backend: AI fare and room-rate estimates are averaged in only within 0.5x to 2x of the tables. `ai_priced` is added to the transport and stays responses.
- backend: `api_cache` table (key, JSON value, expiry) under the in-memory cache.
- backend: `brief` is optional on finalize and pdf. The PDF prints it, and the long Maps URL is now a short "Open in Google Maps" link.

## 0.1.0 (2026-11-30)
- Auth, trips, day-by-day stops, map, place search, weather, budget and share links. Runs with Docker Compose.
