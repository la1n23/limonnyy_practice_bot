# AGENTS.md - Project Guidance

## Import Pattern
All bot modules use relative imports: `from database import db_query` (NOT `from bot.database`).
`main.sh` runs `python bot/zensu_bot.py` setting `bot/` as import root.

## Environment
Required: `TELEGRAM_TOKEN`, `DATABASE_URL`, `POSTGRES_PASSWORD` in `.env` at project root.

## Makefile
- `make init` - Starts postgres, waits 2s, starts bot, waits 5s, runs init.sql. **Order matters.**
- `make reset` - Stops containers, removes pgdata volume
- `make reinit` - reset + init

## Database
- Global `CONNECTION` at module load; `db_query(sql, fetching=True)` - pass `False` for writes
- SQL escaping: only `replace("'", "''")`

## Scheduling (UTC)
Posts: Sundays 21:01 | Reminder: 3h before midnight Mon-Fri | Misfire grace: 180s

## Stickers
Durations: 15/30/60/120/240 min matched by `file_unique_id`. IDs 56-60 blocked. `@Channel_Bot` posts rejected.

## Gotchas
- Bot must be admin to pin/unpin
- `python-telegram-bot` v13.6 (legacy, v20+ breaks async)
- Dockerfile bakes `.env` into image
- No tests; unreachable code in `direct_messages.py` after line 223
