# Interface lane (widget, admin, demo)
- `<auttar-assistant>`: web component with Shadow DOM, small loader that lazy-loads the chat panel. Track the loader size budget.
- Talk to the backend only through the OpenAPI contract. Develop against `make mock`.
- Accessibility is a requirement: keyboard use, ARIA live region for answers and status, contrast, descriptive link text (the source title is the link).
- Show a "checking sources" status, then the verified answer. Never render unverified text.
- Admin console: crawl runs, failures, last success, refresh trigger, conflicts, stale pages, index versions and rollback, audit viewer. Stub data is fine until the endpoints exist.
