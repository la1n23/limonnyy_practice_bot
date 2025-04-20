init:
	docker compose up postgres -d
	sleep 2
	docker compose up bot -d
	sleep 5
	docker compose exec postgres psql -U practice_bot -d postgres -f ./init.sql
dbr:
	docker compose down
	docker volume rm limonnyy_practice_bot_pgdata
