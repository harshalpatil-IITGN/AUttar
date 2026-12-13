PYTHON ?= python

.PHONY: check mock

check:
	$(PYTHON) -B scripts/check_ignores.py
	$(PYTHON) -B -m pytest backend/tests

mock:
	$(PYTHON) -B -m uvicorn backend.app.mock:app --host 127.0.0.1 --port 8001 --no-access-log --no-proxy-headers
