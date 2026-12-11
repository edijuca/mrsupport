"""Autenticação administrativa e gerenciamento de sessão."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from app.api.deps import ip_cliente, token_da_requisicao, usuario_atual
from app.core.config import settings
from app.core.database import get_db
from app.core.security import criar_jwt, decodificar_jwt, hash_token, verificar_senha
from app.models.models import Sessao, Usuario
from app.schemas.api import LoginRequest
from app.services.auditoria import registrar

router = APIRouter(prefix="/auth", tags=["autenticação"])


@router.post("/login")
def login(
    dados: LoginRequest,
    response: Response,
    request: Request,
    db: Session = Depends(get_db),
) -> dict:
    usuario = db.query(Usuario).filter(Usuario.login == dados.login.strip()).first()
    if usuario is None or not usuario.ativo or not verificar_senha(dados.senha, usuario.senha_hash):
        registrar(
            db,
            acao="LOGIN_FALHOU",
            alvo_tipo="usuario",
            alvo_id=dados.login,
            detalhes={"motivo": "credenciais_invalidas"},
            request=request,
            commit=True,
        )
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Credenciais inválidas")
    token, jti, expira_em = criar_jwt(usuario.id, usuario.perfil)
    sessao = Sessao(
        usuario_id=usuario.id,
        jti_hash=hash_token(jti),
        criado_em=datetime.now(timezone.utc),
        expira_em=datetime.now(timezone.utc) + timedelta(seconds=expira_em),
        ip=ip_cliente(request),
        user_agent=request.headers.get("user-agent", "")[:512],
    )
    db.add(sessao)
    usuario.ultimo_acesso = datetime.now(timezone.utc)
    db.flush()
    registrar(
        db,
        acao="LOGIN",
        usuario_id=usuario.id,
        alvo_tipo="usuario",
        alvo_id=usuario.id,
        request=request,
    )
    db.commit()
    response.set_cookie(
        key="mrsupport_session",
        value=token,
        httponly=True,
        secure=settings.cookie_secure or request.url.scheme == "https",
        samesite="strict",
        max_age=expira_em,
        path="/",
    )
    return {
        "access_token": token,
        "token_type": "bearer",
        "expires_in": expira_em,
        "usuario": {
            "id": usuario.id,
            "nome": usuario.nome,
            "login": usuario.login,
            "email": usuario.email,
            "perfil": usuario.perfil,
        },
    }


@router.post("/logout")
def logout(
    response: Response,
    request: Request,
    db: Session = Depends(get_db),
    dados_token: tuple[str | None, str] = Depends(token_da_requisicao),
    usuario: Usuario = Depends(usuario_atual),
) -> dict:
    token, _ = dados_token
    if token:
        jwt_data = decodificar_jwt(token)
        if jwt_data:
            sessao = (
                db.query(Sessao)
                .filter(Sessao.jti_hash == hash_token(str(jwt_data["jti"])))
                .first()
            )
            if sessao and sessao.revogado_em is None:
                sessao.revogado_em = datetime.now(timezone.utc)
    registrar(
        db,
        acao="LOGOUT",
        usuario_id=usuario.id,
        alvo_tipo="usuario",
        alvo_id=usuario.id,
        request=request,
    )
    db.commit()
    response.delete_cookie("mrsupport_session", path="/")
    return {"sucesso": True}


@router.get("/me")
def me(usuario: Usuario = Depends(usuario_atual)) -> dict:
    return {
        "id": usuario.id,
        "nome": usuario.nome,
        "login": usuario.login,
        "email": usuario.email,
        "perfil": usuario.perfil,
        "ultimo_acesso": usuario.ultimo_acesso.isoformat() if usuario.ultimo_acesso else None,
    }
