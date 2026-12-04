# API

Interactive docs: http://localhost:8100/docs. No login: the old account, trip and share routes were removed.

| Method | Path | Purpose |
|---|---|---|
| GET | /api/health | Health check (database) |

## Guest planner

No login. Nothing is stored. Money is in INR. A 502 with `Place data is unavailable right now, try again shortly.` means LocationIQ (suggest, when no built-in region matches) or Foursquare (stays, places) failed, is rate-limited or has no key; retry. `/brief` and `/hero` never fail: they return empty values instead.

| Method | Path | Body | Returns |
|---|---|---|---|
| GET | /api/plan/suggest?q= | 2 to 80 chars | Up to 6 Indian places (name, state, lat, lon), built-in states and regions first |
| POST | /api/plan/transport | origin, destination, travelers | Road distance, transport options cheapest first, `ai_priced` |
| POST | /api/plan/stays | destination, nights, travelers | Up to 60 stays with tier and estimated price range, `ai_priced` |
| POST | /api/plan/places | destination, interests | Up to 14 sights and a 7-day forecast. Each sight has `image_credit_name` and `image_credit_url` (null unless the photo is from Unsplash) |
| POST | /api/plan/brief | origin, destination, days, travelers, budget, tier, interests, place_names | overview, best_time, getting_around, food (5), tips (5), source `gemini` or `none` |
| GET | /api/plan/hero?q= | 2 to 120 chars | Destination photo: url (null if none), credit_name, credit_url |
| POST | /api/plan/finalize | origin, destination, days, travelers, budget, tier, transport, stay, places, brief (optional) | Cost lines, totals, budget verdict, day-by-day plan |
| POST | /api/plan/pdf | same as finalize | `application/pdf` download, with the brief when sent |

Interests: `heritage`, `nature`, `spiritual`, `adventure`, `family`. Tiers: `budget`, `comfort`, `premium`.

`ai_priced` is true when at least one AI price estimate was within 0.5x to 2x of the table price and was averaged in. `brief` with `source: "none"` has empty strings and lists. Show the hero photo's credit as "Photo by {credit_name} on Unsplash", linking to `credit_url`.
