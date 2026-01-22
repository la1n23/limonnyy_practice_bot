# Code Mode - Project Guidance

## Import Pattern
Use relative imports: `from database import db_query` (NOT `from bot.database`).

## Database Writes
`db_query(sql, fetching=False)` for INSERT/UPDATE/DELETE. SQL escaping: `replace("'", "''")` only.

## Template Placeholders
`fill_template()` replaces: `#N`/`№N` → job number, `1 – NN.NN.NNNN` through `5 – NN.NN.NNNN` → dates.

## Constants
- `UTC_PLUS=3` (Moscow time display)
- `DROWN_AFTER=100` (compact format for rank >100)
- `TRUNCATE_LENGTH=15` (name truncation)

## Sticker Matching
Match by `file_unique_id`. Durations: 15/30/60/120/240 min. IDs 56-60 blocked.

## Legacy Library
`python-telegram-bot` v13.6 - do NOT use v20+ async patterns.
