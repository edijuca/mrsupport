"""Aplicação FastAPI do Mr.Support."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app import __version__
from app.api.router import api
from app.core.config import settings
from app.core.database import engine
from app.core.logging_config import configurar_logging
from app.middleware.protecao import ProtecaoMiddleware

log = logging.getLogger("mrsupport")


@asynccontextmanager
async def lifespan(_: FastAPI):
    configurar_logging(settings.log_level)
    try:
        with engine.connect() as conexao:
            conexao.exec_driver_sql("SELECT 1")
        log.info("Banco de dados conectado com sucesso")
    except Exception:
        log.exception("Falha ao conectar ao banco de dados na inicialização")
        raise
    yield
    engine.dispose()


producao = settings.ambiente.lower() == "producao"
app = FastAPI(
    title="Mr.Support API",
    version=__version__,
    description="Central de Diagnóstico e Monitoramento Windows",
    lifespan=lifespan,
    docs_url=None if producao else "/docs",
    redoc_url=None if producao else "/redoc",
    openapi_url=None if producao else "/openapi.json",
)
app.add_middleware(ProtecaoMiddleware)
app.include_router(api)


@app.get("/health", include_in_schema=False)
def health() -> dict:
    return {"status": "ok", "servico": "mrsupport-api", "versao": __version__}


@app.exception_handler(RequestValidationError)
async def validacao_invalida(_: Request, exc: RequestValidationError) -> JSONResponse:
    # Não devolver os valores recebidos: podem conter tokens ou dados sensíveis.
    campos = [
        ".".join(str(parte) for parte in erro.get("loc", [])[1:]) or "corpo"
        for erro in exc.errors()
    ]
    return JSONResponse(
        status_code=400,
        content={"detail": "Dados inválidos", "campos": sorted(set(campos))[:20]},
    )


@app.exception_handler(HTTPException)
async def http_exception(request: Request, exc: HTTPException) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})


@app.exception_handler(Exception)
async def erro_inesperado(request: Request, exc: Exception) -> JSONResponse:
    log.exception(
        "Erro não tratado em %s %s (request_id=%s)",
        request.method,
        request.url.path,
        request.headers.get("x-request-id", "-"),
    )
    return JSONResponse(
        status_code=500,
        content={"detail": "Erro interno do servidor", "request_id": request.headers.get("x-request-id")},
    )
