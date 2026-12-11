"""Alertas: consulta, filtros e mudança de status."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.api.deps import admin_ou_tecnico, usuario_atual
from app.core.database import get_db
from app.models.models import Alerta, Computador
from app.schemas.api import AlertaUpdate
from app.services.auditoria import registrar
from app.services.serializacao import alerta_json

router = APIRouter(prefix="/alertas", tags=["alertas"])


@router.get("/resumo")
def resumo(
    db: Session = Depends(get_db), _: object = Depends(admin_ou_tecnico)
) -> dict:
    linhas = (
        db.query(Alerta.status, Alerta.severidade, func.count(Alerta.id))
        .group_by(Alerta.status, Alerta.severidade)
        .all()
    )
    por_status: dict[str, int] = {}
    por_severidade: dict[str, int] = {}
    for status, severidade, total in linhas:
        por_status[status] = por_status.get(status, 0) + int(total)
        if status in ("aberto", "em_analise"):
            por_severidade[severidade] = por_severidade.get(severidade, 0) + int(total)
    return {
        "por_status": por_status,
        "por_severidade": por_severidade,
        "abertos": por_status.get("aberto", 0),
        "criticos": por_severidade.get("critico", 0),
    }


@router.get("")
def listar(
    computador_id: int | None = None,
    severidade: str | None = None,
    categoria: str | None = None,
    status: str | None = None,
    de: datetime | None = None,
    ate: datetime | None = None,
    pagina: int = Query(default=1, ge=1),
    por_pagina: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    _: object = Depends(admin_ou_tecnico),
) -> dict:
    query = db.query(Alerta)
    if computador_id:
        query = query.filter(Alerta.computador_id == computador_id)
    if severidade:
        query = query.filter(Alerta.severidade == severidade)
    if categoria:
        query = query.filter(Alerta.categoria == categoria)
    if status:
        query = query.filter(Alerta.status == status)
    if de:
        query = query.filter(Alerta.criado_em >= de)
    if ate:
        query = query.filter(Alerta.criado_em <= ate)
    total = query.count()
    itens = (
        query.order_by(Alerta.id.desc())
        .offset((pagina - 1) * por_pagina)
        .limit(por_pagina)
        .all()
    )
    computadores = {
        c.id: c.hostname
        for c in db.query(Computador).filter(Computador.id.in_([a.computador_id for a in itens])).all()
    } if itens else {}
    return {
        "itens": [
            {**alerta_json(a), "hostname": computadores.get(a.computador_id)} for a in itens
        ],
        "total": total,
        "pagina": pagina,
        "por_pagina": por_pagina,
        "paginas": max(1, (total + por_pagina - 1) // por_pagina),
    }


@router.get("/{alerta_id}")
def detalhe(
    alerta_id: int,
    db: Session = Depends(get_db),
    _: object = Depends(admin_ou_tecnico),
) -> dict:
    alerta = db.get(Alerta, alerta_id)
    if alerta is None:
        raise HTTPException(status_code=404, detail="Alerta não encontrado")
    return alerta_json(alerta)


@router.patch("/{alerta_id}")
def atualizar(
    alerta_id: int,
    dados: AlertaUpdate,
    request: Request,
    db: Session = Depends(get_db),
    atual: object = Depends(admin_ou_tecnico),
) -> dict:
    alerta = db.get(Alerta, alerta_id)
    if alerta is None:
        raise HTTPException(status_code=404, detail="Alerta não encontrado")
    anterior = alerta.status
    alerta.status = dados.status
    if dados.responsavel is not None:
        alerta.responsavel = dados.responsavel
    if dados.status in ("resolvido", "ignorado") and anterior not in ("resolvido", "ignorado"):
        alerta.resolvido_em = datetime.now(timezone.utc)
    elif dados.status in ("aberto", "em_analise"):
        alerta.resolvido_em = None
    registrar(
        db,
        acao="ALERTA_STATUS_ALTERADO",
        usuario_id=getattr(atual, "id", None),
        alvo_tipo="alerta",
        alvo_id=alerta_id,
        detalhes={"de": anterior, "para": dados.status},
        request=request,
    )
    db.commit()
    return alerta_json(alerta)
