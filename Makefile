PYTHON ?= python
MOCK_PORT ?= 8001
CRAWL_LIMIT ?= 150
CRAWL_SCOPE ?= /

.PHONY: check mock discover run ingest-local report

check:
	$(PYTHON) -B scripts/check_ignores.py
	$(PYTHON) -B -m pytest backend/tests

mock:
	$(PYTHON) -B -m uvicorn backend.app.mock:app --host 127.0.0.1 --port $(MOCK_PORT) --no-access-log --no-proxy-headers

discover ingest-local report:
	$(PYTHON) -B -m backend.app.ingestion.cli $@

run:
	$(PYTHON) -B -m backend.app.ingestion.cli run --limit $(CRAWL_LIMIT) --scope "$(CRAWL_SCOPE)"
