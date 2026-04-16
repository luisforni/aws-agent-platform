.PHONY: install install-dev install-test lint format type-check test test-unit test-integration test-e2e coverage local-up local-down seed demo clean

install:
	pip install -r requirements/base.txt

install-dev:
	pip install -r requirements/dev.txt

install-test:
	pip install -r requirements/test.txt

lint:
	ruff check src/ tests/

format:
	ruff format src/ tests/
	ruff check --fix src/ tests/

type-check:
	mypy src/

check: lint type-check

test:
	pytest tests/ -v

test-unit:
	pytest tests/unit/ -v

test-integration:
	pytest tests/integration/ -v

test-e2e:
	pytest tests/e2e/ -v

coverage:
	pytest tests/ --cov=src --cov-report=term-missing --cov-report=html

local-up:
	docker compose up -d
	@echo "Waiting for LocalStack..."
	@sleep 5
	python scripts/seed_dynamodb.py

local-down:
	docker compose down

seed:
	python scripts/seed_dynamodb.py

run-local:
	python scripts/run_local.py

demo:
	streamlit run app.py

sam-build:
	sam build

sam-local:
	sam local start-api --env-vars env.local.json

sam-deploy:
	sam deploy --guided

clean:
	find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name ".pytest_cache" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name "htmlcov" -exec rm -rf {} + 2>/dev/null || true
	find . -name "*.pyc" -delete
	rm -f .coverage
