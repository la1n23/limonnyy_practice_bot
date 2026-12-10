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

DEPLOY_HOST ?= kali@151.242.191.13
DEPLOY_KEY ?= $(HOME)/.ssh/serva

.PHONY: deploy
# Deploy the pushed branch. Apply any required SQL migrations separately.
deploy:
	ssh -F /dev/null -o BatchMode=yes -o ConnectTimeout=10 -i "$(DEPLOY_KEY)" "$(DEPLOY_HOST)" 'set -eu; \
		cd ~/limonnyy_practice_bot; \
		umask 077; \
		backup="dump_before_deploy_$$(date +%Y%m%d_%H%M%S).sql"; \
		docker compose exec -T postgres pg_dump -U practice_bot -d postgres > "$$backup"; \
		test -s "$$backup"; \
		echo "Database backup: $$backup"; \
		git pull --ff-only; \
		make rebuild; \
		docker compose ps bot; \
		docker compose logs bot --tail 100'

export TIMER_IP TIMER_PORT

.PHONY: enable-timer disable-timer
enable-timer disable-timer:
	python3 scripts/timer_config.py $@
	docker compose up -d --build --no-deps bot
