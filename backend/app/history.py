from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse, Response

from .adapters.storage.chat_history import RETENTION_DAYS, ChatHistory, owner_id
from .chat_transport import OpaqueId

COOKIE = "auttar_history"
PRIVATE = {"Cache-Control": "no-store"}


def browser_owner(request: Request):
    if request.headers.get("Sec-Fetch-Site") not in (None, "same-origin", "none"):
        raise HTTPException(status_code=403, detail="same_origin_required")
    return owner_id(request.cookies.get(COOKIE))


def install_history(app, history: ChatHistory):
    @app.post("/v1/history/sessions")
    def create(request: Request):
        browser_owner(request)
        session_id, token = history.create(request.cookies.get(COOKIE))
        response = JSONResponse({"id": session_id}, status_code=201, headers=PRIVATE)
        response.set_cookie(COOKIE, token, max_age=RETENTION_DAYS * 86400, httponly=True,
                            samesite="strict", secure=request.url.scheme == "https", path="/v1")
        return response

    @app.get("/v1/history/sessions")
    def sessions(request: Request):
        return JSONResponse({"sessions": history.list(browser_owner(request))}, headers=PRIVATE)

    @app.get("/v1/history/sessions/{session_id}")
    def read(request: Request, session_id: OpaqueId):
        result = history.read(browser_owner(request), session_id)
        if result is None:
            raise HTTPException(status_code=404, detail="session_not_found", headers=PRIVATE)
        return JSONResponse(result, headers=PRIVATE)

    @app.delete("/v1/history/sessions/{session_id}")
    def delete(request: Request, session_id: OpaqueId):
        if not history.delete(browser_owner(request), session_id):
            raise HTTPException(status_code=404, detail="session_not_found", headers=PRIVATE)
        return Response(status_code=204, headers=PRIVATE)
