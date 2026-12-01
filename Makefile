# Reusable Django project template — developer entry point.
#
# `make help` (also the default target) lists everything below.

PYTHON ?= python
DJANGO_SETTINGS_MODULE ?= config.settings.development
export DJANGO_SETTINGS_MODULE

MANAGE := $(PYTHON) manage.py

.PHONY: help install install-prod migrate makemigrations superuser run shell \
	test test-cov lint format format-check check collectstatic \
	tailwind-install tailwind-start tailwind-build clean \
	docker-build docker-up docker-down

help: ## Show this help
	@grep -E '^[a-zA-Z0-9_-]+:.*##' $(MAKEFILE_LIST) | sort | \
		awk 'BEGIN {FS = ":.*##"}; {printf "  \033[36m%-18s\033[0m %s\n", $$1, $$2}'

install: ## Install runtime + dev dependencies (requirements-dev.txt)
	$(PYTHON) -m pip install -r requirements-dev.txt

install-prod: ## Install runtime dependencies only (requirements.txt)
	$(PYTHON) -m pip install -r requirements.txt

migrate: ## Apply database migrations
	$(MANAGE) migrate

makemigrations: ## Create new migrations from model changes
	$(MANAGE) makemigrations

superuser: ## Create a Django superuser
	$(MANAGE) createsuperuser

run: ## Run the dev server (DJANGO_SETTINGS_MODULE=config.settings.development)
	$(MANAGE) runserver

shell: ## Open the Django shell (shell_plus if django-extensions is active)
	$(MANAGE) shell

test: ## Run the test suite
	$(PYTHON) -m pytest

test-cov: ## Run the test suite with a coverage report
	$(PYTHON) -m pytest --cov=apps --cov=config --cov-report=term-missing

lint: ## Check style with flake8
	$(PYTHON) -m flake8 apps config

format: ## Auto-format with isort + black
	$(PYTHON) -m isort apps config
	$(PYTHON) -m black apps config

format-check: ## Check formatting without modifying files (CI-friendly)
	$(PYTHON) -m isort --check-only apps config
	$(PYTHON) -m black --check apps config

check: ## Run Django's system check framework
	$(MANAGE) check

collectstatic: ## Collect static files into STATIC_ROOT
	$(MANAGE) collectstatic --noinput

tailwind-install: ## Install the theme app's node dependencies
	$(MANAGE) tailwind install

tailwind-start: ## Run the Tailwind watcher for local development
	$(MANAGE) tailwind start

tailwind-build: ## Build minified Tailwind CSS for production
	$(MANAGE) tailwind build

clean: ## Remove .pyc files, __pycache__ dirs and coverage artifacts
	find . -type f -name '*.pyc' -delete
	find . -type d -name '__pycache__' -exec rm -rf {} +
	rm -rf .coverage htmlcov .pytest_cache

docker-build: ## Build the docker compose images (compose.yaml, docker/Dockerfile.prod)
	docker compose build

docker-up: ## Start the docker compose stack (db + redis + app) in the background
	docker compose up -d

docker-down: ## Stop the docker compose stack
	docker compose down

.DEFAULT_GOAL := help
