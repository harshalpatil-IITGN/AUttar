"""Loopback API for a verified, extractive answer from one AU page."""

from contextlib import nullcontext
import logging
import os
from pathlib import Path
from time import perf_counter

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, StreamingResponse

from .adapters.ollama import OllamaClient, OllamaSettings
from .adapters.storage.chat_history import ChatHistory
from .chat_transport import ChatRequest, sse
from .domain.live_answer import answer_masked_query
from .domain.live_snapshot import DATABASE, LiveSnapshot
from .guardrails.mask import mask_question
from .history import PRIVATE, browser_owner, install_history
from .telemetry import ChatMonitor, TelemetryMiddleware, TracedSnapshot, activate, install_outcome_capture, start_trace

logger = logging.getLogger(__name__)


def admin_directory():
    """Admin, telemetry and evaluation databases live beside the corpus database by default."""
    configured = (os.environ.get("AUTTAR_ADMIN_DATA_DIR") or "").strip()
    return Path(configured) if configured else DATABASE.parent


def create_app(snapshot: LiveSnapshot | None = None, *, choose=None, answer_model=None,
               history_database=None, admin_data_dir=None, corpus_database=None) -> FastAPI:
    if history_database is None and snapshot is None:
        history_database = DATABASE
    if admin_data_dir is None and snapshot is None:
        admin_data_dir = admin_directory()
    if corpus_database is None and snapshot is None:
        corpus_database = DATABASE
    if os.getenv("AUTTAR_ANSWER_PROVIDER") == "openai" and answer_model is None:
        from .adapters.openai_chat import OpenAIChat, OpenAISettings
        answer_model = OpenAIChat(OpenAISettings.load())
    extractive_model = "extractive excerpt"
    if snapshot is None:
        if answer_model is not None or os.getenv("AUTTAR_RETRIEVAL_PROVIDER") == "pinecone":
            from .adapters.pinecone_retrieval import PineconeSnapshot
            snapshot = PineconeSnapshot.load()
        else:
            settings = OllamaSettings.load()
            client = OllamaClient(settings) if settings is not None else None
            snapshot = LiveSnapshot.load(client=client)
            if client is not None:
                choose = client.choose_excerpt
                extractive_model = f"extractive excerpt, Ollama {settings.model}"
    app = FastAPI(title="AUttar verified chat", openapi_url=None, docs_url=None, redoc_url=None)
    logger.warning("AUttar answer provider: %s", "openai" if answer_model is not None else "extractive")
    from .speech import install_speech
    speech_enabled = install_speech(app)
    history = ChatHistory(history_database) if history_database is not None else None
    if history is not None:
        install_history(app, history)

    # Searches pass straight through to the pinned snapshot; only an active trace observes them.
    traced = TracedSnapshot(snapshot)
    from .admin.pipeline import Pipeline, PipelineBusy, SnapshotGate, publication_namespace
    gate = SnapshotGate()

    def publish_and_reload(database, policy, scope, progress):
        nonlocal snapshot
        from scripts.publish_snapshot import publish_database
        from .adapters.pinecone_retrieval import PineconeSnapshot
        with gate.publish():
            # Local and staging publications must not change the live legacy
            # namespace. The first isolated sync may need a full upsert.
            namespace = publication_namespace()
            snapshot_id = publish_database(database, policy, scope, progress=progress, namespace=namespace)
            replacement = PineconeSnapshot.load()
            snapshot = replacement
            traced.replace_snapshot(replacement)
            return snapshot_id

    def produce(question, locale, context=()):
        """The verified answer function shared by /v1/chat and the benchmark runner."""
        ensure = getattr(snapshot, 'ensure_current', None)
        if ensure:
            ensure()
        if answer_model is not None:
            from .domain.grounded_chat import answer_with_openai
            result = answer_with_openai(traced, question, locale, answer_model, context=context)
        else:
            answer, sources = answer_masked_query(traced, question, locale, choose=choose)
            result = answer, sources, []
        if ensure:
            ensure()
        return result

    def describe():
        embedding = snapshot.manifest.get("embedding", {})
        settings = getattr(answer_model, "settings", None)
        answer_settings = {} if settings is None else {
            key: getattr(settings, key) for key in
            ("suggestions", "suggestion_count", "top_k", "max_tokens", "top_p", "temperature")
            if hasattr(settings, key)}
        return {
            "provider": "openai" if answer_model is not None else "extractive",
            "model": getattr(settings, "model", "unknown") if answer_model is not None else extractive_model,
            "retrieval": "pinecone" if type(snapshot).__name__ == "PineconeSnapshot" else "local snapshot",
            "snapshot_id": snapshot.manifest.get("id", "unknown"),
            "embedding_model": f'{embedding.get("model", "unknown")}:{embedding.get("revision", "unknown")}',
            "answer_settings": answer_settings,
        }

    monitor = None
    if admin_data_dir is not None:
        from .admin.api import install_admin
        install_outcome_capture()
        from .adapters.pinecone_retrieval import PineconeSnapshot
        pipeline = Pipeline(admin_data_dir, corpus_database,
                            publication=publish_and_reload if isinstance(snapshot, PineconeSnapshot)
                            and corpus_database == DATABASE else None)
        telemetry = install_admin(
            app, data_dir=admin_data_dir, snapshot=traced, produce=produce, describe=describe,
            answer_model=answer_model, history_database=history_database, crawl_database=corpus_database,
            speech_enabled=speech_enabled, pipeline=pipeline)
        monitor = ChatMonitor(telemetry, traced, describe)
        app.add_middleware(TelemetryMiddleware, store=telemetry)

    @app.exception_handler(RequestValidationError)
    async def invalid_request(_: Request, __: RequestValidationError):
        return JSONResponse({"fixture": False, "code": "invalid_request"}, status_code=422)

    @app.get("/v1/health")
    def health():
        return {"fixture": False, "mode": "local", "status": "ok"}

    @app.post("/v1/chat")
    def chat(request: ChatRequest, http_request: Request):
        started = perf_counter()
        question = mask_question(request.message)
        locale = request.locale
        session_id = request.session_id
        owner = ""
        if session_id is not None:
            owner = browser_owner(http_request)
            if history is None or not history.owns(owner, session_id):
                raise HTTPException(status_code=404, detail="session_not_found", headers=PRIVATE)
        trace = (start_trace(question, locale, has_session=session_id is not None, started=started)
                 if monitor is not None else None)

        def finish(*args, **kwargs):
            if trace is not None:
                monitor.finish(trace, *args, **kwargs)

        request_snapshot = snapshot

        def verified_events():
            try:
                yield sse("status", {"fixture": False, "stage": "checking_sources"})
                try:
                    context = (history.recent_context(owner, session_id)
                               if answer_model is not None and history and session_id else [])
                    with activate(trace) if trace is not None else nullcontext():
                        answer, sources, followups = produce(question, locale, context)
                    if history is not None and session_id is not None:
                        # The guard also flags credential labels whose values may be free text.
                        saved_question = "[Sensitive question omitted]" if question.sensitive else question.text
                        if not history.save(owner, session_id, saved_question, answer, sources, followups):
                            finish(error_code="session_not_found")
                            yield sse("done", {"fixture": False, "outcome": "error", "code": "session_not_found"})
                            return
                except Exception:
                    # Provider exceptions can carry input or passage text. Emit only a fixed diagnostic.
                    logger.warning("Verified answer processing failed")
                    finish(error_code="answer_unavailable")
                    yield sse("done", {"fixture": False, "outcome": "error", "code": "answer_unavailable"})
                    return
                yield sse("status", {"fixture": False, "stage": "verified"})
                if trace is not None:
                    trace.mark_answer()
                yield sse("answer", answer)
                yield sse("sources", {"fixture": False, "sources": sources})
                yield sse("followups", {"fixture": False, "followups": followups})
                finish(answer, sources, followups)
                yield sse("done", {"fixture": False, "outcome": "ok"})
            finally:
                if trace is not None and not trace.finished:
                    finish(error_code="client_disconnected")

        def events():
            try:
                with gate.read():
                    if request_snapshot is not snapshot:
                        raise PipelineBusy('snapshot_changed')
                    yield from verified_events()
            except PipelineBusy:
                finish(error_code='answer_unavailable')
                yield sse('status', {'fixture': False, 'stage': 'checking_sources'})
                yield sse('done', {'fixture': False, 'outcome': 'error', 'code': 'answer_unavailable'})

        model = request_snapshot.manifest["embedding"]
        return StreamingResponse(
            events(), media_type="text/event-stream",
            headers={
                "Cache-Control": "no-store",
                "X-AUttar-Snapshot": request_snapshot.manifest["id"],
                "X-AUttar-Model-Config": f'{model["model"]}:{model["revision"]}',
            },
        )

    return app
