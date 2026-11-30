# API

Interactive docs: http://localhost:8100/docs. Routes marked * need `Authorization: Bearer <token>`.

| Method | Path | Purpose |
|---|---|---|
| GET | /api/health | Health check |
| POST | /api/auth/register | Create account, returns token |
| POST | /api/auth/login | Sign in, returns token |
| GET, POST | /api/trips * | List or create trips |
| GET, PUT, DELETE | /api/trips/{id} * | Read, update, delete |
| POST | /api/trips/{id}/stops * | Add a stop |
| PUT | /api/trips/{id}/stops/order * | Reorder one day |
| DELETE | /api/trips/{id}/stops/{stop_id} * | Remove a stop |
| POST | /api/trips/{id}/expenses * | Add an expense |
| DELETE | /api/trips/{id}/expenses/{expense_id} * | Remove an expense |
| POST, DELETE | /api/trips/{id}/share * | Create or revoke the share link |
| GET | /api/share/{token} | Public read-only trip |
| GET | /api/places?q= * | Place search |
| GET | /api/trips/{id}/weather * | Daily forecast |
