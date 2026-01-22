# Debug Mode - Project Guidance

## Database Connection
Global `CONNECTION` in `database.py` with infinite retry loop on failure. Check connection state first.

## Common Issues
- Bot not admin → pin/unpin fails silently
- `@Channel_Bot` posts rejected by design
- Sticker IDs 56-60 blocked (legacy)

## Unreachable Code
`direct_messages.py` line 223+ in `add_stickers` is unreachable.

## Environment
Missing `.env` at root causes startup failure. Required: `TELEGRAM_TOKEN`, `DATABASE_URL`, `POSTGRES_PASSWORD`.

## Makefile Order
`make init` sequence matters: postgres → 2s wait → bot → 5s wait → init.sql.

## Library Version
`python-telegram-bot` v13.6 (legacy). v20+ async patterns will break everything.
