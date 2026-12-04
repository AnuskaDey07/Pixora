.PHONY: run run-ml migrate

run:
	./start.sh

run-ml:
	docker compose --profile ml up -d --build
	docker compose exec api flask db upgrade
	./start.sh

migrate:
	docker compose exec api flask db upgrade
