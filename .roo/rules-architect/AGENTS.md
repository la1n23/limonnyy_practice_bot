# Architect Mode - Project Guidance

## Stack
Python 3 + `python-telegram-bot` v13.6 (legacy) + PostgreSQL + Docker Compose.

## Deployment
- Dev: `docker-compose.dev.yaml` - ports exposed, volume mounts for hot reload
- Prod: `docker-compose.yaml` - no ports, restart always, `.env` baked into image

## Startup Sequence
`make init`: postgres → 2s → bot → 5s → init.sql. Order critical.

## Database Design
Single global connection with auto-reconnect. No connection pooling. SQL escaping via `replace("'", "''")`.

## Scheduling
APScheduler with misfire_grace_time=180s. Posts: Sundays 21:01 UTC. Reminders: Mon-Fri 3h before midnight.

## Known Technical Debt
- No tests
- Unreachable code in `direct_messages.py`
- Secrets baked into Docker image
- Legacy library version (v13.6 vs current v20+)
