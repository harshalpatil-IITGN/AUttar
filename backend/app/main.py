"""Loopback Gate 3 API for a verified, extractive answer from one AU page."""

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, StreamingResponse

from .chat_transport import ChatRequest, sse
from .domain.live_answer import answer_query
from .domain.live_snapshot import LiveSnapshot


def create_app(snapshot: LiveSnapshot | None = None) -> FastAPI:
    if snapshot is None:
        snapshot = LiveSnapshot.load()
    app = FastAPI(title="AUttar local citation smoke", openapi_url=None, docs_url=None, redoc_url=None)

    @app.exception_handler(RequestValidationError)
    async def invalid_request(_: Request, __: RequestValidationError):
        return JSONResponse({"fixture": False, "code": "invalid_request"}, status_code=422)

    @app.get("/v1/health")
    def health():
        return {"fixture": False, "mode": "local", "status": "ok"}

    @app.post("/v1/chat")
    def chat(request: ChatRequest):
        def events():
            yield sse("status", {"fixture": False, "stage": "checking_sources"})
            answer, sources = answer_query(snapshot, request.message, request.locale)
            yield sse("status", {"fixture": False, "stage": "verified"})
            yield sse("answer", answer)
            yield sse("sources", {"fixture": False, "sources": sources})
            yield sse("followups", {"fixture": False, "followups": []})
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
