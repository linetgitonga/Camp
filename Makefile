.PHONY: up down logs migrate test-backend test-frontend lint build deploy-staging deploy-prod backup-db config-check

up:
	docker compose up -d --build

down:
	docker compose down

logs:
	docker compose logs -f --tail=200

migrate:
	docker compose run --rm backend python manage.py migrate --check && docker compose run --rm backend python manage.py migrate

migrate-local:
	cd backend && python manage.py migrate --check && python manage.py migrate

smoke:
	bash scripts/smoke.sh

seed:
	docker compose run --rm backend python manage.py seed_demo

test-backend:
	cd backend && pytest -q

test-frontend:
	cd frontend && npm test -- --run

typecheck-frontend:
	cd frontend && npx tsc --noEmit

lint:
	cd backend && ruff check apps config tests && ruff format --check apps config tests

coverage-backend:
	cd backend && pytest -q --cov=apps --cov-report=term-missing --cov-fail-under=80

build:
	docker compose -f docker-compose.staging.yml build

deploy-staging:
	docker compose -f docker-compose.staging.yml up -d

deploy-prod:
	docker compose -f docker-compose.prod.yml up -d

backup-db:
	docker compose -f docker-compose.prod.yml exec db pg_dump -U $${DB_USER:-campaign} $${DB_NAME:-campaign_prod} > backup_$$(shell date +%Y%m%d).sql

config-check:
	docker compose config
	docker compose -f docker-compose.staging.yml config
	docker compose -f docker-compose.prod.yml config
