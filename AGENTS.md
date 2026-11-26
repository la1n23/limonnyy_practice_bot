# AGENTS.md - Project Guidance

## What this is
Telegram bot that runs "пятидневка" (5-day practice) challenges. Users reply to a
pinned post with duration stickers; the bot sums time, tracks streaks, and edits
the pinned leaderboard post in real time. UI and user-facing text are Russian.

Stack: Python 3.8 + `python-telegram-bot` v13.15 (legacy API) + PostgreSQL 17 +
Docker Compose. No framework, no ORM, no migrations tool (raw SQL files run by hand).

## Commands

All orchestration is through the Makefile. There is no test suite and no linter.

- `make init` — start postgres, wait 2s, start bot, wait 5s, run `init.sql`. **Order and sleeps matter.**
- `make reset` — `docker compose down` + delete the `pgdata` volume. **Wipes all data.**
- `make reinit` — reset + init.
- `make migrate` — rebuild bot image and apply `migrations/replace_stickerset.sql`.
- `make dump` — `pg_dump` the DB to `dump_<timestamp>.sql`.
- `docker compose up bot postgres -d` — run without reinitializing the DB.
- Dev variant: `docker compose -f docker-compose.dev.yaml up` (exposes ports 5432/8080/5050, hot-mounts `./` into `/app`).

`main.sh` runs `python bot/zensu_bot.py "$@"`, so `bot/` is the import root.

## Server / deploy
- Access: `ssh kali@151.242.191.13 -i ~/.ssh/serva`, project in `~/limonnyy_practice_bot`
  (containers `limonnyy_practice_bot-bot-1`, `limonnyy_practice_bot-postgres-1`).
- Deploy:
  1. Backup: `docker compose exec -T postgres pg_dump -U practice_bot -d postgres > dump_<ts>.sql`
     (`-T` avoids TTY `\r` in the dump).
  2. `git pull --ff-only`
  3. Apply new files from `migrations/`:
     `docker compose exec -T postgres psql -U practice_bot -d postgres < migrations/<file>.sql`
  4. `make rebuild`; check `docker compose logs bot --tail 100`.

## Environment
`.env` at project root is required and gitignored. Must contain:
- `TELEGRAM_TOKEN`
- `DATABASE_URL` — full psycopg2 DSN, e.g. `postgresql://practice_bot:<password>@postgres:5432/postgres`
- `POSTGRES_PASSWORD`

`README.md` only documents the first two; `DATABASE_URL` is equally required.
The Dockerfile also `COPY .env .env` (secrets baked into the image) and sets
`ENV DATABASE_URL`/`ENV TELEGRAM_TOKEN` from build-time vars. Dev compose passes
`.env` via `env_file`, so runtime values can differ from baked ones.

## Architecture

Single process. `zensu_bot.py:main()` is the entry point: it builds the
`Updater`, registers every handler, collects responses, logs into telegra.ph,
starts polling, then schedules background jobs before `updater.idle()`.

Module map (all in `bot/`):

| Module | Role |
|---|---|
| `zensu_bot.py` | Entry point; handler + job registration |
| `database.py` | Global `CONNECTION`, `db_query()`, `clean_data()` |
| `direct_messages.py` | Admin `/start` conversation (finite-state machine) |
| `post_scheduler.py` | Weekly post creation job |
| `post_updater.py` | `PostUpdater` — rebuilds the pinned leaderboard |
| `bot_functions.py` | `send_job`, `fill_template`, shared helpers |
| `sticker_tracking.py` | Sticker reply handler → records practice |
| `refresh_posts.py` | Daily rebuild of all active posts |
| `reminder.py` | Pings users who haven't checked in |
| `responses.py` | In-memory cache of bot phrases |
| `commands.py` | `/stat` and `/help` |
| `chats_tracking.py` | Add/remove chats on bot join/leave |
| `job_chats.py` | Attach/detach chats to a shared challenge |
| `access.py` | Level 1 reward, `/access` personal join-request link to the second floor (`settings.second_floor_chat_id`), approves only the link owner |
| `greeting.py` | Greets new chat members |
| `unpin_channel_messages.py` | Unpins forwarded channel posts |
| `telegraph_posting.py` | telegra.ph client for `/stat` output |
| `constants.py` | Schedule and formatting constants |

### Data flow (practice tracking)
1. Bot added to a group/channel → `track_chats` inserts a row into `chats`.
2. Admin runs `/start` (conversation in `direct_messages.py`) to attach a job
   type to a chat → `send_job()` posts the pinned leaderboard message and inserts
   a `jobs` row (`message_id`, `chat_id`, `type`, `order_number`).
3. `post_scheduler.post_callback` runs Sundays 21:01 UTC and calls `send_job()`
   for every enabled chat with a `jobs_type`.
4. A user replies to the pinned post with a duration sticker →
   `sticker_tracking.stickers` builds a `PostUpdater`, matches the sticker,
   inserts a `jobs_updates` row, then calls `rebuild_message()` to edit the post.
5. `refresh_posts_job` rebuilds all active posts daily (Mon–Sat) so date
   formatting and "day N" stay current.

### One challenge in many chats (`jobs_posts`)
All chats with the same `chats.jobs_type` share ONE challenge: one `jobs` row per week
per type, one pinned post per chat in `jobs_posts (job_id, chat_id, message_id)`.
A sticker in any of those chats is resolved through `jobs_posts` and
`PostUpdater.rebuild_message()` edits every post of the job. `jobs.chat_id/message_id`
keep only the first post (legacy). Chats are attached/detached in `/start` →
«Пятидневки и чаты» (`job_chats.attach_chat` / `detach_chat`). Migration:
`docker compose exec -T postgres psql -U practice_bot -d postgres < migrations/add_jobs_posts.sql`
(also merges same-week duplicate jobs of one type).

### chats_connection (child → parent)
Jobs are often posted to a **channel** (parent) while users practice in a linked
**group** (child). `chats_connection` maps `child → parent`.
`database.get_effective_job(chat_id)` resolves which effective `(chat_id, message_id)`
a sticker reply in the child chat belongs to. This indirection is why
`PostUpdater.__init__` has two branches: on-demand (tuple from a DB row) vs.
live (a `telegram.Update` sticker reply, where the reply may be a forwarded
channel post).

## Database
- One global `psycopg2` connection created at import in `database.py`.
- `db_query(sql, fetching=True)` — pass `False` for writes. Returns `fetchall()`
  or `None`. Auto-reconnects in an infinite retry loop on any exception.
- SQL escaping is **only** `str.replace("'", "''")`. No parameterized queries.
  All user-provided strings must be escaped this way before interpolation
  (see `parse_job_type`, `write_response`, `update_users`).
- Schema lives in `init.sql` (a full `pg_dump`). Tables: `chats`,
  `chats_connection`, `jobs`, `jobs_types`, `jobs_updates`, `plus_data`,
  `post_templates`, `responses`, `response_types`, `stickers`, `users`.
- No foreign keys. Relationships are by convention (`jobs.type` → `jobs_types.id`,
  `jobs_updates.job_id` → `jobs.id`, `stickers.id` → `jobs_updates.sticker_id`).
- Schema changes are applied by hand-run SQL files (see `migrations/`), not a tool.

## Scheduling (all UTC)
Defined in `constants.py` and `post_scheduler.py`:
- Post: `POST_WEEKDAY=6` (Sunday), `POST_HOUR=21`, `POST_MINUTE=1` → **Sundays 21:01 UTC**.
- Reminder: `REMINDER_DELTA=3`, days 0–4 → **Mon–Fri 18:01 UTC** ("3h before midnight").
- `misfire_grace_time=180`s on APScheduler jobs.
- Job lifetime: `JOB_DAYS_DURATION=7`; `clean_data()` purges old `jobs`,
  `jobs_updates`, `plus_data`.
- `post_callback` retries every 5 min for an hour if the bot starts during the
  Sunday posting window (job named `post_err`), otherwise a daily `post_ok` job.

## Stickers
- Matching is by `file_unique_id`, stored in the misleadingly-named
  `stickers.text_id` column (see `PostUpdater` SQL join and `sticker_tracking.py`).
- Durations map to `stickers.power` (minutes). Current set has **7** durations:
  1, 5, 15, 30, 60, 120, 240 (from `migrations/replace_stickerset.sql`, `limon` pack).
- `init.sql` seeds an older 5-duration set (`minimaal_zensu`, 15–240). The DB state
  depends on whether `make migrate` has run — don't assume which set is active.
- Sticker IDs 56–60 are explicitly rejected (legacy "huge fingers").
- Replies from username `Channel_Bot` are rejected (public-channel forwards don't count).

## Conventions & gotchas
- **Import pattern**: relative imports only — `from database import db_query`,
  never `from bot.database`. Works because `bot/` is on `sys.path`.
- **Legacy library**: `python-telegram-bot` v13.15. Handlers are plain callables
  registered on `Updater.dispatcher`; do not use v20+ `Application`/async patterns.
- Message text is built with `ParseMode.HTML`; `chr(8206)` (LTR mark) is used to
  keep right-to-left/emoji ordering stable. `fill_template()` renders `#N`/`№N`
  and `1 – NN.NN.NNNN` date placeholders with Moscow offset (`UTC_PLUS=3`).
- Bot must be **admin** in a chat to pin/unpin; failures are caught and only
  logged in `send_job()`.
- `Responses` phrases are cached in memory at startup (`Responses.collect()`) and
  must be updated via `Responses.update()` after any DB write, or they go stale
  until restart.
- `/stat` output relies on telegra.ph for alignment (telegram collapses
  whitespace); `TelegraphPost.login()` creates/refreshes the `zensu` account at boot.
- **Disabled features**: the `plus` upvote handler and `inline` stat handler are
  commented out in `zensu_bot.py` (dead features, keep `plus_tracking.py`/`inline.py`).
- **Unreachable code**: `direct_messages.py:add_stickers` returns at line 221, so
  everything after (the actual sticker-insert logic) never runs.
- No tests exist; verify changes by running the bot and exercising handlers.
