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

### Таймер медитации в Telegram

Примените `migrations/add_timer.sql` перед запуском новой версии. В `.env` задайте
`TIMER_WEBAPP_URL` — публичный HTTPS-адрес Mini App. По умолчанию HTTP доступен на
`127.0.0.1:8080` хоста. Для прямого HTTPS укажите `TIMER_BIND=0.0.0.0:8443`
и пути `TIMER_TLS_CERT` и `TIMER_TLS_KEY` внутри тома, смонтированного на
`/timer-tls`. Сервер перечитывает сертификат при его обновлении.
После пересборки команда `/timer` открывает Mini App
из личного чата с ботом и позволяет выбрать от 1 минуты до 4 часов. В обоих чатах должен идти общий закреп пятидневки.

Отсчёт продолжается на сервере. Если закрыть Mini App, запись и посты появятся
после окончания, но сигнал воспроизводится только при открытом приложении.
Отмена до истечения времени не записывает практику. Ответ на пост таймера
сохраняет один отчёт сессии, доступный в `/stat`.

`make disable-timer` отключает Mini App и обработку завершений.
`make enable-timer` включает их снова. Команды сохраняют состояние в `.env`
и пересоздают только контейнер бота. Таймеры, начатые до отключения,
сохраняются в базе. Просроченные таймеры будут обработаны после включения.

После смены публичного IP запустите на новом сервере
`make enable-timer TIMER_IP=<новый_публичный_IP>`. Команда выпустит сертификат
для нового IP, настроит его продление через cron и обновит HTTPS-адрес в
`.env`. Для проверки Let's Encrypt порт 80 должен быть свободен и доступен
из интернета. Mini App использует порт 8443. Если он занят, укажите другой
доступный порт через `TIMER_PORT`. Для уже настроенного HTTPS-прокси
достаточно обновить `TIMER_WEBAPP_URL` в `.env` и вызвать `make enable-timer`
без параметра `TIMER_IP`.
