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
| JWT_SECRET | Token signing key, 32 characters or more |
| GEOCODER_USER_AGENT | Identifies the app to Nominatim |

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
