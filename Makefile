init:
	docker compose up postgres -d
	sleep 2
	docker compose up bot -d
	sleep 5
	docker compose exec postgres psql -U practice_bot -d postgres -f ./init.sql
reset:
	docker compose down
	docker volume rm limonnyy_practice_bot_pgdata | true
reinit: reset init
migrate:
	docker compose down
	docker compose up bot -d --build
	docker compose exec postgres psql -U practice_bot -d postgres -f ./migrations/replace_stickerset.sql
dump:
	docker compose exec postgres pg_dump -U practice_bot -d postgres > dump_$(shell date +%Y%m%d_%H%M%S).sql
restore:
	docker compose exec -T postgres psql -U practice_bot -d postgres < $(FILE)
rebuild:
	docker compose up bot -d --build
restart:
	docker compose restart bot

export TIMER_IP TIMER_PORT

.PHONY: enable-timer disable-timer
enable-timer disable-timer:
	python3 scripts/timer_config.py $@
	docker compose up -d --build --no-deps bot
