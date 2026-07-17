.PHONY: api web install-api install-web test seed-hint

install-api:
	python3 -m venv .venv
	. .venv/bin/activate && pip install -r apps/api/requirements.txt

install-web:
	cd apps/web && npm install

api:
	. .venv/bin/activate && cd apps/api && python main.py

web:
	cd apps/web && npm run dev

test:
	. .venv/bin/activate && cd apps/api && pytest

seed-hint:
	@echo "With API running: curl -X POST http://127.0.0.1:8000/api/ingest/seed"
