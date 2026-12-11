"""Middleware transversal: limites, CSRF, rate limit, headers e erros."""

from __future__ import annotations

import secrets

from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.config import settings
from app.core.rate_limit import LimiteExcedido, permitir
from app.services.configuracoes import carregar

METODOS_MUTANTES = {"POST", "PUT", "PATCH", "DELETE"}
METODOS_SEGUROS_DE_AGENTE = {"POST"}


class ProtecaoMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        caminho = request.url.path
        request_id = secrets.token_hex(8)

        if not caminho.startswith("/api/"):
            resposta = await call_next(request)
            self._headers(resposta, request, request_id)
            return resposta

        # Limite de tamanho (defesa em profundidade; Nginx também limita).
        tamanho = request.headers.get("content-length")
        if tamanho and tamanho.isdigit() and int(tamanho) > settings.max_payload_bytes:
            return JSONResponse({"detail": "Payload excede o limite permitido"}, status_code=413)

        with SessionScope() as db:
            try:
                config = carregar(db)
                if caminho.startswith("/api/v1/auth/login"):
                    permitir(f"login:{request.client.host if request.client else '?'}",
                             int(config["rate_login_por_minuto"]))
                elif caminho.startswith("/api/v1/agent/"):
                    token = request.headers.get("x-mrsupport-token") or request.headers.get(
                        "x-mrsupport-install-token"
                    ) or "sem-token"
                    from app.core.security import hash_token

                    permitir(f"agente:{hash_token(token)[:24]}", int(config["rate_agent_por_minuto"]))
                else:
                    permitir(
                        f"api:{request.client.host if request.client else '?'}", 300, 60
                    )
            except LimiteExcedido as exc:
                resposta = JSONResponse(
                    {"detail": "Muitas requisições. Tente novamente em instantes."},
                    status_code=429,
                    headers={"Retry-After": str(exc.retry_after)},
                )
                self._headers(resposta, request, request_id)
                return resposta

        if (
            request.method in METODOS_MUTANTES
            and not caminho.startswith("/api/v1/agent/")
            and not caminho.startswith("/api/v1/auth/login")
            and not request.headers.get("authorization", "").lower().startswith("bearer ")
            and request.headers.get("x-mrsupport-csrf") != "1"
        ):
            resposta = JSONResponse(
                {"detail": "Cabeçalho anti-CSRF ausente"}, status_code=403
            )
            self._headers(resposta, request, request_id)
            return resposta

        resposta = await call_next(request)
        self._headers(resposta, request, request_id)
        return resposta

    @staticmethod
    def _headers(resposta, request: Request, request_id: str) -> None:
        resposta.headers["X-Request-ID"] = request_id
        resposta.headers["X-Content-Type-Options"] = "nosniff"
        resposta.headers["X-Frame-Options"] = "DENY"
        resposta.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        resposta.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
        resposta.headers["Cross-Origin-Opener-Policy"] = "same-origin"
        if request.url.scheme == "https":
            resposta.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"


class SessionScope:
    """Abre uma sessão curta somente para ler configurações no middleware."""

    def __enter__(self):
        from app.core.database import SessionLocal

        self.db = SessionLocal()
        return self.db

    def __exit__(self, *_):
        self.db.close()
