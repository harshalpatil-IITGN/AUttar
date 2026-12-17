"""Loopback API for a verified, extractive answer from one AU page."""

import logging
import os

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, StreamingResponse

from .adapters.ollama import OllamaClient, OllamaSettings
from .chat_transport import ChatRequest, sse
from .domain.live_answer import answer_masked_query
from .domain.live_snapshot import LiveSnapshot
from .guardrails.mask import mask_question

logger = logging.getLogger(__name__)


def create_app(snapshot: LiveSnapshot | None = None, *, choose=None, answer_model=None) -> FastAPI:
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

    @app.exception_handler(RequestValidationError)
    async def invalid_request(_: Request, __: RequestValidationError):
        return JSONResponse({"fixture": False, "code": "invalid_request"}, status_code=422)

    @app.get("/v1/health")
    def health():
        return {"fixture": False, "mode": "local", "status": "ok"}

    @app.post("/v1/chat")
    def chat(request: ChatRequest):
        question = mask_question(request.message)
        locale = request.locale

        def events():
            yield sse("status", {"fixture": False, "stage": "checking_sources"})
            try:
                if answer_model is not None:
                    from .domain.grounded_chat import answer_with_openai
                    answer, sources, followups = answer_with_openai(snapshot, question, locale, answer_model)
                else:
                    answer, sources = answer_masked_query(snapshot, question, locale, choose=choose)
                    followups = []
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
