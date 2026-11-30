# Architecture

```
browser ──> frontend (Next.js) ──/api/*──> backend (FastAPI) ──> db (PostgreSQL)
   │                                          ├──> Nominatim (place search)
   └──> OpenStreetMap tiles                   └──> Open-Meteo (weather)
```

## Data model

| Table | Columns |
|---|---|
| users | id, email (unique), password_hash |
| trips | id, owner_id, title, destination, start_date, end_date, budget, share_token (unique, nullable) |
| stops | id, trip_id, day, position, name, latitude, longitude, note |
| expenses | id, trip_id, amount, category, spent_on |

Deleting a trip deletes its stops and expenses.

## Rules

- Auth is a JWT bearer token (7 days), kept in the browser's localStorage.
- Another user's trip returns 404.
- A shared trip shows the itinerary only, never budget or expenses.
- A trip lasts 1 to 60 days and cannot be shortened past a day that has stops.
- Place searches are cached in memory and throttled, so the backend runs one worker.
- Weather uses the first stop's coordinates, or the geocoded destination if there are no stops.
