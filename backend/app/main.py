"""Loopback API for a verified, extractive answer from one AU page."""

import logging
import os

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

logger = logging.getLogger(__name__)


def create_app(snapshot: LiveSnapshot | None = None, *, choose=None, answer_model=None,
               history_database=None) -> FastAPI:
    if history_database is None and snapshot is None:
        history_database = DATABASE
    if os.getenv("AUTTAR_ANSWER_PROVIDER") == "openai" and answer_model is None:
        from .adapters.openai_chat import OpenAIChat, OpenAISettings
        answer_model = OpenAIChat(OpenAISettings.load())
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
    app = FastAPI(title="AUttar verified chat", openapi_url=None, docs_url=None, redoc_url=None)
    logger.warning("AUttar answer provider: %s", "openai" if answer_model is not None else "extractive")
    from .speech import install_speech
    install_speech(app)
    history = ChatHistory(history_database) if history_database is not None else None
    if history is not None:
        install_history(app, history)

    @app.exception_handler(RequestValidationError)
    async def invalid_request(_: Request, __: RequestValidationError):
        return JSONResponse({"fixture": False, "code": "invalid_request"}, status_code=422)

    @app.get("/v1/health")
    def health():
        return {"fixture": False, "mode": "local", "status": "ok"}

    @app.post("/v1/chat")
    def chat(request: ChatRequest, http_request: Request):
        question = mask_question(request.message)
        locale = request.locale
        session_id = request.session_id
        owner = ""
        if session_id is not None:
            owner = browser_owner(http_request)
            if history is None or not history.owns(owner, session_id):
                raise HTTPException(status_code=404, detail="session_not_found", headers=PRIVATE)

        def events():
            yield sse("status", {"fixture": False, "stage": "checking_sources"})
            try:
                if answer_model is not None:
                    from .domain.grounded_chat import answer_with_openai
                    context = history.recent_context(owner, session_id) if history and session_id else []
                    answer, sources, followups = answer_with_openai(
                        snapshot, question, locale, answer_model, context=context)
                else:
                    answer, sources = answer_masked_query(snapshot, question, locale, choose=choose)
                    followups = []
                if history is not None and session_id is not None:
                    # The guard also flags credential labels whose values may be free text.
                    saved_question = "[Sensitive question omitted]" if question.sensitive else question.text
                    if not history.save(owner, session_id, saved_question, answer, sources, followups):
                        yield sse("done", {"fixture": False, "outcome": "error", "code": "session_not_found"})
                        return
            except Exception:
                # Provider exceptions can carry input or passage text. Emit only a fixed diagnostic.
                logger.warning("Verified answer processing failed")
                yield sse("done", {"fixture": False, "outcome": "error", "code": "answer_unavailable"})
                return
            yield sse("status", {"fixture": False, "stage": "verified"})
            yield sse("answer", answer)
            yield sse("sources", {"fixture": False, "sources": sources})
            yield sse("followups", {"fixture": False, "followups": followups})
            yield sse("done", {"fixture": False, "outcome": "ok"})

        model = snapshot.manifest["embedding"]
        return StreamingResponse(
            events(), media_type="text/event-stream",
            headers={
                "Cache-Control": "no-store",
                "X-AUttar-Snapshot": snapshot.manifest["id"],
                "X-AUttar-Model-Config": f'{model["model"]}:{model["revision"]}',
            },
        )

    return app
