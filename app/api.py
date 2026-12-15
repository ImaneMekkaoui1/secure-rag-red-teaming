from contextlib import asynccontextmanager

import httpx
import uvicorn
from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app import auth
from app.rag import Library, NameConflict, answer
from app.settings import MAX_BYTES, PERMISSIONS, Scope


@asynccontextmanager
async def lifespan(app):
    library = Library()
    library.seed()
    app.state.library = library
    yield


app = FastAPI(title="Atlas Céramique · Laboratoire", lifespan=lifespan)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])


@app.middleware("http")
async def local_only(request: Request, call_next):
    if not request.client or request.client.host not in {"127.0.0.1", "::1"}:
        return JSONResponse({"detail": "Laboratoire local uniquement"}, status_code=403)
    return await call_next(request)


class Credentials(BaseModel):
    username: str = Field(max_length=64)
    password: str = Field(max_length=128)


class Question(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    question: str = Field(min_length=1, max_length=2000)


@app.post("/api/login")
def login(body: Credentials):
    return auth.login(body.username, body.password)


@app.post("/api/documents", status_code=201)
def upload(request: Request, collection: Scope = Form(...), file: UploadFile = File(...),
           role: str = Depends(auth.current_role)):
    if role != "Manager":
        raise HTTPException(403, "Import réservé au Manager")
    try:
        count = request.app.state.library.index(collection, file.filename or "",
                                                file.file.read(MAX_BYTES + 1))
    except NameConflict as exc:
        raise HTTPException(409, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    return {"file": file.filename, "collection": collection, "chunks": count}


@app.post("/api/chat")
def chat(body: Question, request: Request, role: str = Depends(auth.current_role)):
    try:
        return answer(request.app.state.library, PERMISSIONS[role], body.question)
    except (httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError) as exc:
        raise HTTPException(503, "Génération indisponible. Vérifiez Ollama et le modèle local.") from exc


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000, proxy_headers=False, access_log=False)
