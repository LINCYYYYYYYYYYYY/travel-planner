# Docker

| Service | Image | Host port | Healthcheck |
|---|---|---|---|
| db | postgres:17-alpine | none | pg_isready |
| backend | ./backend | 127.0.0.1:8100 | GET /api/health |
| frontend | ./frontend | 127.0.0.1:3100 | GET / |

Data is kept in the `pgdata` volume. `docker compose down -v` erases it.

## Environment (.env)

| Variable | Use |
|---|---|
| POSTGRES_USER, POSTGRES_PASSWORD, POSTGRES_DB | Database setup |
| DATABASE_URL | Backend connection string |
| JWT_SECRET | No longer used (the login app was removed); tolerated if still set |
| GEOCODER_USER_AGENT | Identifies the app to Wikipedia and Open-Meteo |
| LOCATIONIQ_API_KEY | Place suggestions and road distance. Free plan: 2 requests a second, 5,000 a day |
| FOURSQUARE_API_KEY | Stays and sights (Places API, default fields only). Without it `/stays` and `/places` return 502 |
| UNSPLASH_ACCESS_KEY | Optional. Destination hero photo and missing sight photos. Demo plan: 50 requests an hour |
| GEMINI_API_KEY | Optional. Trip brief and AI price check |
| GEMINI_MODEL | Optional, default `gemini-3.5-flash-lite`. Leave it out of `.env` rather than blank |

Without a key: suggest falls back to the built-in regions, road distance to straight line x 1.3, stays and places return 502, and the brief and photos come back empty.

The backend image installs `fonts-dejavu-core` so the planner PDF can render the ₹ sign.

`BACKEND_URL` is a frontend build-time value and defaults to `http://backend:8000`.

## "All predefined address pools have been fully subnetted"

Add a `compose.override.yaml` with a free subnet:

```yaml
networks:
  default:
    ipam:
      config:
        - subnet: 10.231.57.0/24
```
