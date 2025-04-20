docker compose down postgres
docker volume rm zensubot_pgdata
docker compose up postgres
