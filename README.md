# Practice bot

.env file
```
TELEGRAM_TOKEN=
POSTGRES_PASSWORD=
DATABASE_URL=postgresql://practice_bot:ВАШ_ПАРОЛЬ@postgres:5432/postgres
```

`DATABASE_URL` uses the same value as `POSTGRES_PASSWORD` for the password, and the Compose service name `postgres` as the host (not `localhost`).

# First Run
```
make init
```

# Clean DB
Will WIPE all data!
```
make reset
```

# Run
```
docker compose up bot postgres -d
```

# Backup / Restore
Dump the database to a timestamped SQL file:
```
make dump
```

Restore a dump (e.g. when migrating to another server):
```
make restore FILE=dump_20260811_120000.sql
```

The dump is a full `pg_dump` (schema + data), so on a fresh server just start postgres and restore — no `make init` needed first:
```
docker compose up postgres -d
make restore FILE=dump_20260811_120000.sql
```
