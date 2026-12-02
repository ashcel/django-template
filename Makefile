# Developer entry point. `make help` (the default target) lists everything.

UV ?= uv
RUN := $(UV) run
MANAGE := $(RUN) python manage.py

.DEFAULT_GOAL := help
.PHONY: help install run test cov lint fmt typecheck check schema deploy ci

help: ## Show this help
	@grep -E '^[a-zA-Z0-9_-]+:.*##' $(MAKEFILE_LIST) | sort | \
		awk 'BEGIN {FS = ":.*##"}; {printf "  \033[36m%-12s\033[0m %s\n", $$1, $$2}'

install: ## Sync the virtualenv from uv.lock (runtime + dev groups)
	$(UV) sync --frozen

run: ## Run the dev server
	$(MANAGE) runserver

test: ## Run the test suite
	$(RUN) pytest

cov: ## Tests in parallel with the 85% branch-coverage gate
	$(RUN) pytest -n auto --cov --cov-branch --cov-fail-under=85

lint: ## Ruff lint + format check (no changes written)
	$(RUN) ruff check .
	$(RUN) ruff format --check .

fmt: ## Auto-fix lint issues and format the code
	$(RUN) ruff check --fix .
	$(RUN) ruff format .

typecheck: ## Run mypy with the django-stubs plugin
	$(RUN) mypy .

check: ## Run Django's system check framework
	$(MANAGE) check

schema: ## Migration drift + OpenAPI validation, with and without the optional modules (fails on any warning)
	$(MANAGE) makemigrations --check --dry-run
	$(MANAGE) spectacular --validate --fail-on-warn --file $${TMPDIR:-/tmp}/django-template-schema.yml
	DJANGO_SETTINGS_MODULE=config.settings.test $(RUN) python manage.py makemigrations --check --dry-run
	DJANGO_SETTINGS_MODULE=config.settings.test $(RUN) python manage.py spectacular --validate --fail-on-warn --file $${TMPDIR:-/tmp}/django-template-schema-all.yml

deploy: ## Build and restart the systemd service from the current branch (refuses while the DB is behind)
	./deploy/deploy.sh

ci: install lint typecheck check schema cov ## Everything CI runs, in order
