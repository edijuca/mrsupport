"""Dependências de autenticação e autorização."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Callable

from fastapi import Depends, Header, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.datas import utc
from app.core.security import decodificar_jwt, hash_token, token_valido
from app.models.models import Agente, Sessao, Usuario


def ip_cliente(request: Request) -> str:
    return request.client.host if request.client else "desconhecido"


def token_da_requisicao(
    request: Request, authorization: str | None = Header(default=None)
) -> tuple[str | None, str]:
    if authorization and authorization.lower().startswith("bearer "):
        return authorization.split(" ", 1)[1].strip(), "bearer"
    cookie = request.cookies.get("mrsupport_session")
    if cookie:
        return cookie, "cookie"
    return None, "nenhum"


def usuario_atual(
    request: Request,
    db: Session = Depends(get_db),
    dados_token: tuple[str | None, str] = Depends(token_da_requisicao),
) -> Usuario:
    token, origem = dados_token
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Autenticação necessária")
    payload = decodificar_jwt(token)
    if not payload or origem != "bearer" and request.cookies.get("mrsupport_session") != token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Sessão inválida")
    jti_hash = hash_token(str(payload["jti"]))
    sessao = (
        db.query(Sessao)
        .filter(Sessao.jti_hash == jti_hash, Sessao.revogado_em.is_(None))
        .first()
    )
    agora = datetime.now(timezone.utc)
    if sessao is None or utc(sessao.expira_em) < agora:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Sessão expirada ou revogada")
    usuario = db.get(Usuario, int(payload["sub"]))
    if usuario is None or not usuario.ativo:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Usuário inativo")
    ultimo = utc(usuario.ultimo_acesso)
    if ultimo is None or (agora - ultimo).total_seconds() > 60:
        usuario.ultimo_acesso = agora
        db.commit()
    return usuario


def exigir_perfis(*perfis: str) -> Callable:
    def dependencia(usuario: Usuario = Depends(usuario_atual)) -> Usuario:
        if usuario.perfil not in perfis:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Sem permissão para esta operação")
        return usuario

    return dependencia


admin_ou_tecnico = exigir_perfis("admin", "tecnico")
somente_admin = exigir_perfis("admin")


def agente_atual(
    db: Session = Depends(get_db),
    x_mrsupport_token: str | None = Header(default=None, alias="X-MrSupport-Token"),
) -> Agente:
    if not x_mrsupport_token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token do agente necessário")
    token_hash = hash_token(x_mrsupport_token)
    agente = db.query(Agente).filter(Agente.token_hash == token_hash).first()
    if agente is None or agente.revogado_em is not None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token do agente inválido ou revogado")
    if not token_valido(x_mrsupport_token, agente.token_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token do agente inválido")
    return agente
