# Travel Planner

Plan a trip day by day: pin places on a map, check the weather, track spending and share a read-only link.

**Stack:** Next.js, TypeScript, Tailwind · FastAPI, SQLAlchemy · PostgreSQL · Leaflet and OpenStreetMap · Docker Compose

## Run it

```bash
cp .env.example .env      # then change the database password and JWT_SECRET
docker compose up -d --build --wait
```

- App: http://localhost:3100
- API docs: http://localhost:8100/docs

If you change `POSTGRES_PASSWORD`, change it inside `DATABASE_URL` too.

## Test

```bash
docker compose run --rm backend pytest
docker run --rm -v "$PWD/frontend":/src:ro node:24-alpine sh -c \
  "cp -r /src /app && cd /app && npm ci && npm run typecheck && npm test"
```

## Limits

- Place search uses the public Nominatim server: one request per second, search on submit only.
- Weather comes from [Open-Meteo](https://open-meteo.com/), free for non-commercial use. It covers the next 16 days.
- Money is shown in rupees.
- Tables are created at startup. There are no migrations yet.
- Meant for local use. Before hosting it publicly, add HTTPS and login rate limiting.

See [docs/](docs/README.md).
