"""Local development server with the same routes as the Lambda API.

    uvicorn local_api:app --reload --port 8000        (from backend/)

Uses data/extracted if present, otherwise the hand-labelled answer key.
Set USE_BEDROCK=1 to call Amazon Bedrock for plans and image checks.
"""

import os

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from notice_map.api import dispatch
from notice_map.store import LocalStore

app = FastAPI(title="Notice Map (local)")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173"], allow_methods=["*"])

store = LocalStore()
models = None
if os.environ.get("USE_MODELS") == "1" or os.environ.get("USE_BEDROCK") == "1":
    from notice_map.llm import make_models

    models = make_models()


@app.api_route("/api/{path:path}", methods=["GET", "POST"])
async def route(path: str, request: Request):
    body = await request.json() if request.method == "POST" else None
    status, payload = dispatch(
        request.method, f"/api/{path}", dict(request.query_params), body, store, models
    )
    return JSONResponse(payload, status_code=status)
