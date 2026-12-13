"""Loopback fixture API. It initializes no provider, crawler or persistence."""

import json
from threading import Lock
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, FastAPI, Header, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict, StringConstraints

from .index_contract import chunk_prefix, compatible_snapshot
from .mock_fixtures import CHAT, FIXTURE, ORIGIN, PATHS, TIME, chat_scenario, fact_conflict, snapshots

Locale = Literal["en", "hi", "hinglish"]
Scope = Literal["all", "savings", "fixed-deposit"]
OpaqueId = Annotated[str, StringConstraints(pattern=r"^[a-zA-Z0-9_-]{1,64}$")]


class ObjectRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ChatRequest(ObjectRequest):
    message: Annotated[str, StringConstraints(min_length=1, max_length=2000, pattern=r"\S")]
    locale: Locale = "en"
    session_id: OpaqueId | None = None


class RefreshRequest(ObjectRequest):
    scope: Scope


class RollbackRequest(ObjectRequest):
    snapshot_id: Annotated[str, StringConstraints(min_length=1)]


def require_admin(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(HTTPBearer(auto_error=False))],
):
    # These are public mock scenario selectors, never production credentials.
    roles = {"mock-admin": "admin", "mock-viewer": "viewer"}
    role = roles.get(credentials.credentials) if credentials else None
    if role is None:
        raise HTTPException(401, "authentication_required", headers={"WWW-Authenticate": "Bearer"})
    if role != "admin":
        raise HTTPException(403, "admin_required")


def sse(event, payload):
    return f"event: {event}\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n"


def verified_citations(answer, sources):
    cited_items = [*answer["claims"], *answer.get("options", [])]
    if channel := answer.get("handoff_channel"):
        cited_items.append(channel)
    cited_ids = {source_id for item in cited_items for source_id in item["source_ids"]}
    source_ids = {entry["id"] for entry in sources}
    return (
        answer.get("verified") is True
        and cited_ids == source_ids
        and len(source_ids) == len(sources)
        and all(
            entry["url"].startswith(ORIGIN + "/")
            and entry["id"] == chunk_prefix(entry["url"]) + "1"
            for entry in sources
        )
    )


def chat_events(path, locale):
    yield sse("status", {**FIXTURE, "stage": "checking_sources"})
    answer, sources, followups = chat_scenario(path, locale)
    if not verified_citations(answer, sources):
        yield sse("done", {**FIXTURE, "outcome": "error", "code": "verification_failed"})
        return
    yield sse("status", {**FIXTURE, "stage": "verified"})
    yield sse("answer", answer)
    yield sse("sources", {**FIXTURE, "sources": sources})
    yield sse("followups", {**FIXTURE, "followups": followups})
    yield sse("done", {**FIXTURE, "outcome": "ok"})


def crawl_run(run_id, scope, state, started_at=None, finished_at=None, failure_code=None):
    return {
        **FIXTURE, "run_id": run_id, "scope": scope, "status": state,
        "started_at": started_at, "finished_at": finished_at, "failure_code": failure_code,
    }


def create_app():
    app = FastAPI(title="AUttar fixture API", openapi_url=None, docs_url=None, redoc_url=None)
    public = APIRouter(prefix="/v1")
    admin = APIRouter(prefix="/v1/admin", dependencies=[Depends(require_admin)])
    versions = {item["id"]: item for item in snapshots()}
    active_id = "fixture-current"
    runs = {
        "fixture-success": crawl_run("fixture-success", "all", "succeeded", TIME, TIME),
        "fixture-failure": crawl_run(
            "fixture-failure", "fixed-deposit", "failed", TIME, TIME, "fixture_timeout"
        ),
    }
    refresh_keys = {}
    audit_entries = []
    lock = Lock()

    def record(action):
        audit_entries.append({
            "id": f"fixture-audit-{len(audit_entries) + 1}",
            "action": action, "at": TIME, "actor_role": "admin",
        })

    @app.exception_handler(RequestValidationError)
    async def invalid_request(_: Request, __: RequestValidationError):
        return JSONResponse({**FIXTURE, "code": "invalid_request"}, status_code=422)

    @app.exception_handler(HTTPException)
    async def http_error(_: Request, error: HTTPException):
        return JSONResponse(
            {**FIXTURE, "code": error.detail}, status_code=error.status_code, headers=error.headers
        )

    @public.get("/health")
    def health():
        return {**FIXTURE, "mode": "mock", "status": "ok"}

    @public.get("/config")
    def config():
        return {
            **FIXTURE, "mode": "mock", "paths": PATHS, "locales": list(CHAT),
            "planned_local_defaults": {
                "llm": "llama3.1:8b", "fallback": "3–4B Ollama model", "embeddings": "bge-m3",
            },
        }

    @public.post("/chat")
    def chat(
        request: ChatRequest,
        scenario: Annotated[str, Header(alias="X-AUttar-Mock-Path")] = "ANSWER",
    ):
        if scenario not in PATHS:
            raise HTTPException(422, "unknown_fixture_path")
        return StreamingResponse(
            chat_events(scenario, request.locale),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-store"},
        )

    @admin.get("/crawl/runs")
    def list_runs():
        with lock:
            return {**FIXTURE, "runs": list(runs.values()), "last_success_at": TIME}

    @admin.get("/crawl/runs/{run_id}")
    def get_run(run_id: str):
        with lock:
            if run_id not in runs:
                raise HTTPException(404, "run_not_found")
            return runs[run_id]

    @admin.post("/crawl/refresh", status_code=202)
    def refresh(request: RefreshRequest, key: Annotated[OpaqueId, Header(alias="Idempotency-Key")]):
        with lock:
            if key in refresh_keys:
                run = runs[refresh_keys[key]]
                if run["scope"] != request.scope:
                    raise HTTPException(409, "idempotency_conflict")
                return run
            run_id = f"fixture-refresh-{len(refresh_keys) + 1}"
            run = crawl_run(run_id, request.scope, "queued")
            refresh_keys[key] = run_id
            runs[run_id] = run
            record("refresh")
            return run

    @admin.get("/conflicts")
    def conflicts():
        return {**FIXTURE, "conflicts": [fact_conflict()]}

    @admin.get("/stale")
    def stale():
        return {
            **FIXTURE, "pages": [
                {"url": f"{ORIGIN}/fixed-deposit-archive", "last_checked_at": TIME,
                 "reason": "fixture_past_review_date"}
            ]
        }

    @admin.get("/index/versions")
    def list_versions():
        with lock:
            return {
                **FIXTURE, "versions": [
                    {**item, "status": "active" if item["id"] == active_id else "ready"}
                    for item in versions.values()
                ],
            }

    @admin.post("/index/rollback")
    def rollback(request: RollbackRequest):
        nonlocal active_id
        with lock:
            candidate = versions.get(request.snapshot_id)
            if candidate is None:
                raise HTTPException(404, "snapshot_not_found")
            if not compatible_snapshot(candidate, versions[active_id]):
                raise HTTPException(409, "incompatible_snapshot")
            if active_id != request.snapshot_id:
                active_id = request.snapshot_id
                record("rollback")
            return {**FIXTURE, "active_snapshot_id": active_id}

    @admin.get("/audit")
    def audit():
        with lock:
            record("audit_read")
            return {**FIXTURE, "entries": list(audit_entries)}

    app.include_router(public)
    app.include_router(admin)
    return app


app = create_app()
