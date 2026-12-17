import hashlib
import json
from pathlib import Path

import pytest
import yaml
from fastapi.testclient import TestClient
from jsonschema import Draft202012Validator, FormatChecker, ValidationError
from openapi_spec_validator import validate
from referencing import Registry, Resource

from backend.app import mock
from backend.app.index_contract import chunk_prefix, compatible_snapshot, index_name
from backend.app.mock_fixtures import PATHS, sample_chunk, snapshots

CONTRACTS = Path(__file__).resolve().parents[2] / "contracts"
BASE = "https://contracts.auttar.invalid/v1/"
SCHEMAS = {p.name: json.loads(p.read_text(encoding="utf-8")) for p in CONTRACTS.glob("*.schema.json")}
REGISTRY = Registry().with_resources(
    (BASE + name, Resource.from_contents(content)) for name, content in SCHEMAS.items()
)
SPEC = yaml.safe_load((CONTRACTS / "openapi.yaml").read_text(encoding="utf-8"))
ADMIN = {"Authorization": "Bearer mock-admin"}
ADMIN_ROUTES = [
    ("GET", "/crawl/runs", "runList"),
    ("GET", "/crawl/runs/fixture-success", "run"),
    ("POST", "/crawl/refresh", "run"),
    ("GET", "/conflicts", "conflictList"),
    ("GET", "/stale", "staleList"),
    ("GET", "/index/versions", "versionList"),
    ("POST", "/index/rollback", "rollbackResult"),
    ("GET", "/audit", "auditList"),
]


@pytest.fixture
def client():
    with TestClient(mock.create_app()) as http:
        yield http


def assert_schema(document, schema):
    Draft202012Validator(
        {"$ref": BASE + schema.removeprefix("./")},
        registry=REGISTRY, format_checker=FormatChecker(),
    ).validate(document)


def assert_json(response, route, method="get"):
    response_ref = SPEC["paths"][route][method]["responses"][str(response.status_code)]
    assert response.headers["content-type"].startswith("application/json")
    assert_schema(response.json(), response_ref["content"]["application/json"]["schema"]["$ref"])
    assert response.json()["fixture"] is True


def parse_stream(response):
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    schema = SPEC["paths"]["/v1/chat"]["post"]["responses"]["200"]["x-event-schema"]["$ref"]
    events = []
    for frame in response.text.strip().split("\n\n"):
        event_line, data_line = frame.splitlines()
        event = {"event": event_line.removeprefix("event: "), "data": json.loads(data_line[6:])}
        assert_schema(event, schema)
        assert event["data"]["fixture"] is True
        events.append(event)
    return events


def test_openapi_and_routes(client):
    validate(SPEC, base_uri=(CONTRACTS / "openapi.yaml").as_uri())
    for schema in SCHEMAS.values():
        Draft202012Validator.check_schema(schema)

    actual = {
        (path, method) for path, operation in client.app.openapi()["paths"].items()
        for method in operation if method in {"get", "post"}
    }
    declared = {
        (path, method) for path, operation in SPEC["paths"].items()
        if not operation.get("x-verified-api-only")
        for method in operation if method in {"get", "post"}
    }
    assert actual == declared
    for path, method in declared:
        if path.startswith("/v1/admin/"):
            operation = SPEC["paths"][path][method]
            assert operation["x-required-role"] == "admin"
            assert operation["security"] == [{"adminBearer": []}]


@pytest.mark.parametrize("path", ["/v1/health", "/v1/config"])
def test_public_json(client, path):
    response = client.get(path)
    assert response.status_code == 200
    assert_json(response, path)


@pytest.mark.parametrize("locale", ["en", "hi", "hinglish"])
@pytest.mark.parametrize("path", PATHS)
def test_verified_chat_stream(client, path, locale):
    question = "Synthetic input marker that may never be echoed"
    request = {"message": question, "locale": locale}
    assert_schema(request, "chat-stream.schema.json#/$defs/request")
    response = client.post("/v1/chat", json=request, headers={"X-AUttar-Mock-Path": path})
    assert question not in response.text
    assert response.headers["cache-control"] == "no-store"
    events = parse_stream(response)
    assert [item["event"] for item in events] == [
        "status", "status", "answer", "sources", "followups", "done"
    ]
    checking, verified, answer, sources, _, done = (item["data"] for item in events)
    assert checking["stage"] == "checking_sources"
    assert verified["stage"] == "verified"
    assert answer["verified"] and answer["path"] == path and answer["language"] == locale
    assert done["outcome"] == "ok"
    assert mock.verified_citations(answer, sources["sources"])
    if path == "CANNOT_FIND":
        assert not sources["sources"] and not answer["claims"]
    if locale == "hi":
        assert any("\u0900" <= char <= "\u097f" for char in response.text)


def test_bad_citations_block_reveal(client, monkeypatch):
    original = mock.chat_scenario

    def broken_fixture(path, locale):
        answer, sources, followups = original(path, locale)
        answer["claims"][0]["source_ids"] = ["0" * 40 + "#1"]
        return answer, sources, followups

    monkeypatch.setattr(mock, "chat_scenario", broken_fixture)
    events = parse_stream(client.post("/v1/chat", json={"message": "fixture"}))
    assert [event["event"] for event in events] == ["status", "done"]
    assert events[-1]["data"]["code"] == "verification_failed"


@pytest.mark.parametrize("body", [
    {"message": " "}, {"message": "x" * 2001}, {"message": "fixture", "locale": "invalid"},
    {"message": "fixture", "raw_question": "private-synthetic-marker"},
])
def test_invalid_chat_is_redacted(client, caplog, body):
    response = client.post("/v1/chat", json=body)
    assert response.status_code == 422
    assert_json(response, "/v1/chat", "post")
    assert response.json() == {"fixture": True, "code": "invalid_request"}
    assert "private-synthetic-marker" not in caplog.text


def admin_call(client, method, suffix, headers):
    kwargs = {"headers": headers}
    if suffix == "/crawl/refresh":
        kwargs = {"headers": {**headers, "Idempotency-Key": "fixture-1"},
                  "json": {"scope": "all"}}
    if suffix == "/index/rollback":
        kwargs["json"] = {"snapshot_id": "fixture-prior"}
    return client.request(method, "/v1/admin" + suffix, **kwargs)


@pytest.mark.parametrize("method,suffix,schema", ADMIN_ROUTES)
def test_admin_requires_identity_and_role(client, method, suffix, schema):
    path = "/v1/admin" + suffix.replace("fixture-success", "{run_id}")
    for headers, status in (
        ({}, 401), ({"Authorization": "Bearer unknown-mock"}, 401),
        ({"Authorization": "Bearer mock-viewer"}, 403), (ADMIN, 202 if suffix == "/crawl/refresh" else 200),
    ):
        response = admin_call(client, method, suffix, headers)
        assert response.status_code == status
        assert_json(response, path, method.lower())
        if status in (200, 202):
            assert_schema(response.json(), f"admin.schema.json#/$defs/{schema}")


def test_refresh_retries_and_conflict(client):
    url = "/v1/admin/crawl/refresh"
    headers = {**ADMIN, "Idempotency-Key": "fixture-repeat"}
    first = client.post(url, headers=headers, json={"scope": "all"})
    second = client.post(url, headers=headers, json={"scope": "all"})
    different = client.post(url, headers=headers, json={"scope": "fixed-deposit"})
    assert first.status_code == second.status_code == 202
    assert first.json() == second.json()
    assert different.status_code == 409
    assert_json(different, url, "post")
    run_id = first.json()["run_id"]
    assert client.get(f"/v1/admin/crawl/runs/{run_id}", headers=ADMIN).json() == first.json()
    assert client.get("/v1/admin/crawl/runs/missing", headers=ADMIN).status_code == 404


def test_snapshot_rollbacks_are_compatible(client):
    url = "/v1/admin/index/rollback"
    for name, status in (("fixture-incompatible", 409), ("missing", 404), ("fixture-prior", 200)):
        response = client.post(url, headers=ADMIN, json={"snapshot_id": name})
        assert response.status_code == status
        assert_json(response, url, "post")

    versions = client.get("/v1/admin/index/versions", headers=ADMIN).json()["versions"]
    assert [entry["id"] for entry in versions if entry["status"] == "active"] == ["fixture-prior"]
    for item in versions:
        dims = item["embedding"]["dimension"]
        assert item["index_name"] == index_name(item["embedding"]["model"], dims)

    active, prior, different = snapshots()
    assert compatible_snapshot(prior, active)
    assert different["embedding"]["dimension"] == active["embedding"]["dimension"]
    assert not compatible_snapshot(different, active)


def test_chunk_identity_and_prefix_delete_contract():
    chunk = sample_chunk()
    assert_schema(chunk, "chunk.schema.json")
    prefix = hashlib.sha1(chunk["url"].encode(), usedforsecurity=False).hexdigest() + "#"
    assert chunk_prefix(chunk["url"]) == prefix
    assert chunk["id"] == prefix + "1"
    other_id = chunk_prefix("https://au-example.invalid/fixed-deposit") + "1"
    indexed = [chunk["id"], prefix + "2", other_id]
    assert [identity for identity in indexed if not identity.startswith(prefix)] == [other_id]
    with pytest.raises(ValidationError):
        assert_schema({**chunk, "id": prefix + "0"}, "chunk.schema.json")
