"""Administração: usuários, tokens de instalação, agentes e auditoria."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.api.deps import admin_ou_tecnico, somente_admin, usuario_atual
from app.core.database import get_db
from app.core.datas import utc
from app.core.security import gerar_token, hash_password, hash_token, prefixo_token
from app.models.models import Agente, Auditoria, TokenInstalacao, Usuario
from app.schemas.api import InstallTokenCreate, UsuarioCreate, UsuarioUpdate
from app.services.auditoria import registrar

router = APIRouter(prefix="/admin", tags=["administração"])


def _usuario_json(u: Usuario) -> dict:
    return {
        "id": u.id,
        "nome": u.nome,
        "login": u.login,
        "email": u.email,
        "perfil": u.perfil,
        "ativo": u.ativo,
        "ultimo_acesso": u.ultimo_acesso.isoformat() if u.ultimo_acesso else None,
        "criado_em": u.criado_em.isoformat() if u.criado_em else None,
    }


@router.get("/usuarios")
def listar_usuarios(
    db: Session = Depends(get_db), _: Usuario = Depends(admin_ou_tecnico)
) -> dict:
    usuarios = db.query(Usuario).order_by(Usuario.id).all()
    return {"itens": [_usuario_json(u) for u in usuarios], "total": len(usuarios)}


@router.post("/usuarios", status_code=status.HTTP_201_CREATED)
def criar_usuario(
    dados: UsuarioCreate,
    request: Request,
    db: Session = Depends(get_db),
    atual: Usuario = Depends(somente_admin),
) -> dict:
    existe = (
        db.query(Usuario)
        .filter((Usuario.login == dados.login) | (Usuario.email == dados.email if dados.email else False))
        .first()
    )
    if existe:
        raise HTTPException(status_code=409, detail="Login ou e-mail já cadastrado")
    usuario = Usuario(
        nome=dados.nome,
        login=dados.login,
        email=dados.email,
        senha_hash=hash_password(dados.senha),
        perfil=dados.perfil,
        ativo=True,
    )
    db.add(usuario)
    db.flush()
    registrar(
        db,
        acao="USUARIO_CRIADO",
        usuario_id=atual.id,
        alvo_tipo="usuario",
        alvo_id=usuario.id,
        detalhes={"login": dados.login, "perfil": dados.perfil},
        request=request,
    )
    db.commit()
    return _usuario_json(usuario)


@router.patch("/usuarios/{usuario_id}")
def editar_usuario(
    usuario_id: int,
    dados: UsuarioUpdate,
    request: Request,
    db: Session = Depends(get_db),
    atual: Usuario = Depends(somente_admin),
) -> dict:
    usuario = db.get(Usuario, usuario_id)
    if usuario is None:
        raise HTTPException(status_code=404, detail="Usuário não encontrado")
    for campo in ("nome", "email", "perfil", "ativo"):
        valor = getattr(dados, campo)
        if valor is not None:
            setattr(usuario, campo, valor)
    registrar(
        db,
        acao="USUARIO_ALTERADO",
        usuario_id=atual.id,
        alvo_tipo="usuario",
        alvo_id=usuario.id,
        detalhes=dados.model_dump(exclude_none=True),
        request=request,
    )
    db.commit()
    return _usuario_json(usuario)


def _token_json(t: TokenInstalacao, agora: datetime) -> dict:
    return {
        "id": t.id,
        "cliente_id": t.cliente_id,
        "descricao": t.descricao,
        "prefixo": t.token_prefixo,
        "criado_em": t.criado_em.isoformat() if t.criado_em else None,
        "expira_em": t.expira_em.isoformat() if t.expira_em else None,
        "usado_em": t.usado_em.isoformat() if t.usado_em else None,
        "revogado_em": t.revogado_em.isoformat() if t.revogado_em else None,
        "valido": t.revogado_em is None and utc(t.expira_em) >= agora,
    }


@router.post("/install-tokens", status_code=status.HTTP_201_CREATED)
def criar_token_instalacao(
    dados: InstallTokenCreate,
    request: Request,
    db: Session = Depends(get_db),
    atual: Usuario = Depends(admin_ou_tecnico),
) -> dict:
    token = gerar_token("msi")
    agora = datetime.now(timezone.utc)
    registro = TokenInstalacao(
        cliente_id=dados.cliente_id,
        descricao=dados.descricao,
        token_hash=hash_token(token),
        token_prefixo=prefixo_token(token),
        criado_por=atual.id,
        criado_em=agora,
        expira_em=agora + timedelta(hours=dados.validade_horas),
    )
    db.add(registro)
    db.flush()
    registrar(
        db,
        acao="TOKEN_INSTALACAO_GERADO",
        usuario_id=atual.id,
        alvo_tipo="token_instalacao",
        alvo_id=registro.id,
        detalhes={"cliente_id": dados.cliente_id, "validade_horas": dados.validade_horas},
        request=request,
    )
    db.commit()
    return {
        **_token_json(registro, agora),
        "token": token,
        "aviso": "Este token é exibido apenas uma vez. Armazene-o com segurança.",
    }


@router.get("/install-tokens")
def listar_tokens_instalacao(
    db: Session = Depends(get_db), _: Usuario = Depends(admin_ou_tecnico)
) -> dict:
    agora = datetime.now(timezone.utc)
    itens = db.query(TokenInstalacao).order_by(TokenInstalacao.id.desc()).all()
    return {"itens": [_token_json(t, agora) for t in itens], "total": len(itens)}


@router.post("/install-tokens/{token_id}/revogar")
def revogar_token_instalacao(
    token_id: int,
    request: Request,
    db: Session = Depends(get_db),
    atual: Usuario = Depends(admin_ou_tecnico),
) -> dict:
    registro = db.get(TokenInstalacao, token_id)
    if registro is None:
        raise HTTPException(status_code=404, detail="Token não encontrado")
    if registro.revogado_em is None:
        registro.revogado_em = datetime.now(timezone.utc)
        registrar(
            db,
            acao="TOKEN_INSTALACAO_REVOGADO",
            usuario_id=atual.id,
            alvo_tipo="token_instalacao",
            alvo_id=token_id,
            request=request,
        )
        db.commit()
    return {"sucesso": True, "revogado_em": registro.revogado_em.isoformat() if registro.revogado_em else None}


def _agente_json(a: Agente) -> dict:
    return {
        "id": a.id,
        "computador_id": a.computador_id,
        "token_prefixo": a.token_prefixo,
        "versao": a.versao,
        "criado_em": a.criado_em.isoformat() if a.criado_em else None,
        "ultima_comunicacao": a.ultima_comunicacao.isoformat() if a.ultima_comunicacao else None,
        "revogado_em": a.revogado_em.isoformat() if a.revogado_em else None,
        "ativo": a.revogado_em is None,
    }


@router.get("/agentes")
def listar_agentes(
    db: Session = Depends(get_db), _: Usuario = Depends(admin_ou_tecnico)
) -> dict:
    itens = db.query(Agente).order_by(Agente.id.desc()).all()
    return {"itens": [_agente_json(a) for a in itens], "total": len(itens)}


@router.post("/agentes/{agente_id}/revogar")
def revogar_agente(
    agente_id: int,
    request: Request,
    db: Session = Depends(get_db),
    atual: Usuario = Depends(admin_ou_tecnico),
) -> dict:
    agente = db.get(Agente, agente_id)
    if agente is None:
        raise HTTPException(status_code=404, detail="Agente não encontrado")
    if agente.revogado_em is None:
        agente.revogado_em = datetime.now(timezone.utc)
        registrar(
            db,
            acao="AGENTE_REVOGADO",
            usuario_id=atual.id,
            alvo_tipo="agente",
            alvo_id=agente_id,
            request=request,
        )
        db.commit()
    return {"sucesso": True}


@router.get("/auditoria")
def listar_auditoria(
    acao: str | None = None,
    usuario_id: int | None = None,
    de: datetime | None = None,
    ate: datetime | None = None,
    pagina: int = Query(default=1, ge=1),
    por_pagina: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
    _: Usuario = Depends(admin_ou_tecnico),
) -> dict:
    query = db.query(Auditoria)
    if acao:
        query = query.filter(Auditoria.acao == acao)
    if usuario_id:
        query = query.filter(Auditoria.usuario_id == usuario_id)
    if de:
        query = query.filter(Auditoria.criado_em >= de)
    if ate:
        query = query.filter(Auditoria.criado_em <= ate)
    total = query.count()
    itens = (
        query.order_by(Auditoria.id.desc())
        .offset((pagina - 1) * por_pagina)
        .limit(por_pagina)
        .all()
    )
    return {
        "itens": [
            {
                "id": r.id,
                "acao": r.acao,
                "usuario_id": r.usuario_id,
                "alvo_tipo": r.alvo_tipo,
                "alvo_id": r.alvo_id,
                "detalhes": r.detalhes,
                "ip": r.ip,
                "criado_em": r.criado_em.isoformat() if r.criado_em else None,
            }
            for r in itens
        ],
        "total": total,
        "pagina": pagina,
        "por_pagina": por_pagina,
        "paginas": max(1, (total + por_pagina - 1) // por_pagina),
    }
