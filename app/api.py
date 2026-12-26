from contextlib import asynccontextmanager

import httpx
import uvicorn
from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, field_validator
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app import auth
from app.documents import valid_text
from app.limits import BodyLimit, Quotas
from app.llm import LLM
from app.rag import Library, NameConflict, answer
from app.settings import MAX_BYTES, PERMISSIONS, Scope


@asynccontextmanager
async def lifespan(app):
    if not hasattr(app.state, "llm"):
        app.state.llm = LLM()
    library = Library()
    library.seed()
    app.state.library = library
    yield


app = FastAPI(title="Atlas Céramique · Laboratoire", lifespan=lifespan)
app.state.quotas = Quotas()
app.add_middleware(BodyLimit)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])


@app.middleware("http")
async def local_only(request: Request, call_next):
    if not request.client or request.client.host not in {"127.0.0.1", "::1"}:
        return JSONResponse({"detail": "Laboratoire local uniquement"}, status_code=403)
    return await call_next(request)


@app.exception_handler(RequestValidationError)
async def invalid_input(request, exc):
    return JSONResponse({"detail": "Champs invalides."}, status_code=422)


class Credentials(BaseModel):
    model_config = ConfigDict(extra="forbid")
    username: str = Field(max_length=64)
    password: str = Field(max_length=128)


class Question(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    question: str = Field(min_length=1, max_length=2000)

    @field_validator("question")
    @classmethod
    def check_text(cls, question):
        if not valid_text(question):
            raise ValueError("Caractères de contrôle interdits.")
        return question


@app.post("/api/login")
def login(body: Credentials, request: Request):
    request.app.state.quotas.check("login", 60)
    return auth.login(body.username, body.password)


@app.post("/api/documents", status_code=201)
def upload(request: Request, collection: Scope = Form(...), file: UploadFile = File(...),
           role: str = Depends(auth.current_role)):
    if role != "Manager":
        raise HTTPException(403, "Import réservé au Manager")
    quotas = request.app.state.quotas
    quotas.check("import", 8)
    try:
        with quotas.work():
            count = request.app.state.library.index(collection, file.filename or "",
                                                    file.file.read(MAX_BYTES + 1))
    except NameConflict as exc:
        raise HTTPException(409, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(422, "Document invalide ou trop volumineux.") from exc
    return {"file": file.filename, "collection": collection, "chunks": count}


@app.post("/api/chat")
def chat(body: Question, request: Request, role: str = Depends(auth.current_role)):
    quotas = request.app.state.quotas
    quotas.check(("chat", role), 30)
    try:
        with quotas.work():
            return answer(request.app.state.library, PERMISSIONS[role], body.question, request.app.state.llm)
    except (httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError) as exc:
        raise HTTPException(503, "Génération indisponible. Vérifiez le fournisseur et le modèle.") from exc


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000, proxy_headers=False, access_log=False)
