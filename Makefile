# CineMatch task runner (AGENTS.md §4). Everything runs in containers via Podman.
COMPOSE ?= podman compose -f infra/docker-compose.yml
BACKEND := $(COMPOSE) run --rm --no-deps backend
BACKEND_DB := $(COMPOSE) run --rm backend  # also starts db/redis
FRONTEND := $(COMPOSE) run --rm --no-deps frontend
ML := $(COMPOSE) --profile ml run --rm ml

.PHONY: setup data dev migrate migration seed tmdb lint format typecheck test-backend \
	test-frontend test test-ml notebook eda train eval loadtest api-client build todo

setup:  ## Copy .env, build images, install frontend packages and git hooks
	@test -f .env || cp .env.example .env
	$(COMPOSE) build
	$(FRONTEND) npm ci
	@if command -v pre-commit >/dev/null; then pre-commit install; \
	else echo 'pre-commit not found: pip install --user pre-commit==4.7.0, then pre-commit install'; fi

dev:  ## Start db, redis, backend, frontend
	$(COMPOSE) up --build

lint:
	$(BACKEND) sh -c "ruff check . && ruff format --check ."
	$(FRONTEND) npm run lint

format:
	$(BACKEND) sh -c "ruff check --fix . && ruff format ."
	$(FRONTEND) npm run format

typecheck:
	$(BACKEND) mypy app tests
	$(FRONTEND) npm run typecheck

test-backend:
	$(BACKEND_DB) pytest

test-frontend:
	$(FRONTEND) npm test

test: test-backend test-frontend

build:
	podman build -t cinematch-backend backend
	podman build -t cinematch-frontend frontend

migrate:
	$(BACKEND_DB) alembic upgrade head

migration:
	@test -n "$(m)" || (echo 'usage: make migration m="describe change"' && exit 1)
	$(BACKEND_DB) alembic revision --autogenerate -m "$(m)"

data:  ## MovieLens latest-small, 1M and 25M (pick with sets="small 25m")
	scripts/download_movielens.sh $(or $(sets),small 1m 25m)

seed:
	$(BACKEND_DB) python -m app.cli.seed_movies --data-dir /data/raw/ml-latest-small

tmdb:  ## Cache TMDB posters/overviews (n=200 by default; needs TMDB_API_KEY)
	$(BACKEND_DB) python -m app.cli.cache_tmdb --limit $(or $(n),200)

notebook:  ## JupyterLab in the ml container on http://localhost:8888
	$(COMPOSE) --profile ml run --rm --service-ports ml jupyter lab --ip=0.0.0.0 --no-browser --allow-root

eda:  ## Re-run the EDA notebook top to bottom (needs ml-latest-small and ml-25m)
	$(ML) jupyter nbconvert --to notebook --execute --inplace ml/notebooks/01_eda.ipynb

test-ml:  ## pytest exit code 5 means no tests collected yet (ml/tests fills up in Phase 2)
	$(ML) sh -c 'pytest ml/tests; s=$$?; if [ $$s -eq 5 ]; then echo "no ML tests yet"; exit 0; fi; exit $$s'

# Not built yet: arrive in later phases (AGENTS.md §14).
train eval loadtest api-client: todo
todo:
	@echo "'$(MAKECMDGOALS)' is not implemented yet (see AGENTS.md §14)." && exit 1
