# Travel Planner

Plan a trip in India without signing up. Pick where you start and where you are going. Then choose how to travel, where to stay and what to see, and get a day-by-day plan with an estimated cost in rupees, checked against your budget, as a PDF.

**Stack:** Next.js, TypeScript, Tailwind · FastAPI, SQLAlchemy · PostgreSQL · Leaflet and OpenStreetMap · Docker Compose

## Run it

```bash
cp .env.example .env      # then change the database password and add the API keys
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

- Guest planner prices are estimates from per-km fare tables and per-tier stay and food tables, not live fares.
- Stays and sights come from Foursquare, so `FOURSQUARE_API_KEY` is needed: without it, or when Foursquare is out of credits, those steps return 502. Place suggestions need `LOCATIONIQ_API_KEY`, except for the built-in states and regions. The free Foursquare tier has no room rates or star ratings, so each stay's price is a tier range guessed from its name and type.
- With `GEMINI_API_KEY` set, an AI estimate of fares and room rates is averaged into the tables, but only when it is within 0.5x to 2x of the table price. It is still an estimate, and the AI-written trip brief can be wrong too.
- Optional keys (LocationIQ, Foursquare, Unsplash, Gemini) are all on free plans: LocationIQ allows 2 requests a second and 5,000 a day, Unsplash 50 an hour, and Gemini sometimes answers 503 or takes 10 seconds or more. Answers are cached in the database. When Gemini is down, the brief is empty and prices use the tables.
- Foursquare sight data has errors (venues with wrong categories or borrowed names). Hotels, restaurants, shops and names whose Wikipedia page is far away are filtered out, but some noise remains.
- Weather comes from [Open-Meteo](https://open-meteo.com/), free for non-commercial use. The planner shows 7 days.
- Money is shown in rupees.
- Tables are created at startup. There are no migrations yet.
- The login, saved trips and share links were removed. Their tables stay untouched in existing databases.
- Meant for local use. Before hosting it publicly, add HTTPS and rate limiting.

See [docs/](docs/README.md).
