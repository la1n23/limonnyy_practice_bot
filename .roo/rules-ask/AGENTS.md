# Ask Mode - Project Guidance

## Architecture
Single-process bot using `python-telegram-bot` v13.6 (legacy, NOT v20+). PostgreSQL backend.

## Import Structure
`bot/` is import root. All modules use relative imports: `from database import db_query`.

## Key Modules
- `zensu_bot.py` - Entry point, handler registration
- `database.py` - Global CONNECTION, `db_query()` function
- `post_scheduler.py` - APScheduler jobs (Sundays 21:01 UTC)
- `sticker_tracking.py` - Duration mapping (15/30/60/120/240 min)

## Docker Setup
- Dev: ports 8080, 5432, 5050 exposed; code mounted
- Prod: no ports; restart always; `.env` baked into image

## No Tests
Project has no test suite.
