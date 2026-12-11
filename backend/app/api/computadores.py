"""Consulta detalhada de computadores e histórico."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.api.deps import admin_ou_tecnico, usuario_atual
from app.core.database import get_db
from app.models.models import Alerta, Coleta, Computador, EventoWindows, Processo, ServicoWindows
from app.schemas.api import ComputadorUpdate
from app.services.auditoria import registrar
from app.services.configuracoes import carregar
from app.services.serializacao import alerta_json, coleta_json, computador_json, contadores_alertas

router = APIRouter(prefix="/computadores", tags=["computadores"])

ORDEM_PERMITIDA = {
    "hostname": Computador.hostname,
    "ultima_comunicacao": Computador.ultima_comunicacao,
    "status": Computador.status,
    "id": Computador.id,
    "cpu_modelo": Computador.cpu_modelo,
}


@router.get("")
def listar(
    busca: str | None = None,
    cliente_id: int | None = None,
    status: str | None = None,
    ordenar: str = "hostname",
    direcao: str = "asc",
    pagina: int = Query(default=1, ge=1),
    por_pagina: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    _: object = Depends(admin_ou_tecnico),
) -> dict:
    config = carregar(db)
    query = db.query(Computador)
    if busca:
        termo = f"%{busca.strip()}%"
        query = query.filter(
            func.lower(Computador.hostname).like(func.lower(termo))
            | func.lower(func.coalesce(Computador.nome_amigavel, "")).like(func.lower(termo))
            | func.lower(func.coalesce(Computador.ultimo_ip, "")).like(func.lower(termo))
            | func.lower(func.coalesce(Computador.modelo, "")).like(func.lower(termo))
        )
    if cliente_id:
        query = query.filter(Computador.cliente_id == cliente_id)
    total = query.count()
    coluna = ORDEM_PERMITIDA.get(ordenar, Computador.hostname)
    ordem = coluna.desc() if direcao.lower() == "desc" else coluna.asc()
    itens = (
        query.order_by(ordem)
        .offset((pagina - 1) * por_pagina)
        .limit(por_pagina)
        .all()
    )
    contadores = contadores_alertas(db, [c.id for c in itens])
    serializados = []
    for c in itens:
        dados = computador_json(db, c, config, contadores.get(c.id, {"total": 0, "criticos": 0}))
        if status and dados["status"] != status:
            continue
        serializados.append(dados)
    return {
        "itens": serializados,
        "total": total,
        "pagina": pagina,
        "por_pagina": por_pagina,
        "paginas": max(1, (total + por_pagina - 1) // por_pagina),
    }


@router.get("/{computador_id}")
def detalhe(
    computador_id: int,
    db: Session = Depends(get_db),
    _: object = Depends(admin_ou_tecnico),
) -> dict:
    config = carregar(db)
    c = db.get(Computador, computador_id)
    if c is None:
        raise HTTPException(status_code=404, detail="Computador não encontrado")
    dados = computador_json(db, c, config)
    ultima = (
        db.query(Coleta)
        .filter(Coleta.computador_id == c.id)
        .order_by(Coleta.coletado_em.desc())
        .first()
    )
    dados["ultima_coleta"] = coleta_json(ultima) if ultima else None
    dados["total_coletas"] = db.query(Coleta).filter(Coleta.computador_id == c.id).count()
    return dados


@router.patch("/{computador_id}")
def editar(
    computador_id: int,
    dados: ComputadorUpdate,
    request: Request,
    db: Session = Depends(get_db),
    atual: object = Depends(admin_ou_tecnico),
) -> dict:
    c = db.get(Computador, computador_id)
    if c is None:
        raise HTTPException(status_code=404, detail="Computador não encontrado")
    alteracoes = dados.model_dump(exclude_none=True)
    for campo, valor in alteracoes.items():
        setattr(c, campo, valor)
    registrar(
        db,
        acao="COMPUTADOR_ALTERADO",
        usuario_id=getattr(atual, "id", None),
        alvo_tipo="computador",
        alvo_id=computador_id,
        detalhes=alteracoes,
        request=request,
    )
    db.commit()
    return computador_json(db, c, carregar(db))


@router.get("/{computador_id}/metricas")
def metricas(
    computador_id: int,
    horas: int = Query(default=24, ge=1, le=24 * 30),
    db: Session = Depends(get_db),
    _: object = Depends(admin_ou_tecnico),
) -> dict:
    desde = datetime.now(timezone.utc) - timedelta(hours=horas)
    coletas = (
        db.query(Coleta)
        .filter(Coleta.computador_id == computador_id, Coleta.coletado_em >= desde)
        .order_by(Coleta.coletado_em.asc())
        .all()
    )
    return {
        "pontos": [
            {
                "coletado_em": c.coletado_em.isoformat(),
                "cpu_percent": c.cpu_percent,
                "ram_percent": c.memoria_percent,
                "disco_livre_min_percent": c.disco_livre_percent,
            }
            for c in coletas
        ],
        "horas": horas,
    }


def _paginar(query, pagina: int, por_pagina: int, chave: str, serializar, modelo) -> dict:
    total = query.count()
    itens = (
        query.order_by(modelo.id.desc())
        .offset((pagina - 1) * por_pagina)
        .limit(por_pagina)
        .all()
    )
    return {
        chave: [serializar(i) for i in itens],
        "total": total,
        "pagina": pagina,
        "por_pagina": por_pagina,
        "paginas": max(1, (total + por_pagina - 1) // por_pagina),
    }


@router.get("/{computador_id}/coletas")
def coletas(
    computador_id: int,
    pagina: int = Query(default=1, ge=1),
    por_pagina: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    _: object = Depends(admin_ou_tecnico),
) -> dict:
    query = db.query(Coleta).filter(Coleta.computador_id == computador_id)
    return _paginar(query, pagina, por_pagina, "itens", coleta_json, Coleta)


@router.get("/{computador_id}/eventos")
def eventos(
    computador_id: int,
    pagina: int = Query(default=1, ge=1),
    por_pagina: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    _: object = Depends(admin_ou_tecnico),
) -> dict:
    query = db.query(EventoWindows).filter(EventoWindows.computador_id == computador_id)
    return _paginar(
        query, pagina, por_pagina, "itens",
        lambda e: {
            "id": e.id,
            "log": e.log,
            "origem": e.origem,
            "event_id": e.event_id,
            "nivel": e.nivel,
            "mensagem": e.mensagem,
            "event_record_id": e.event_record_id,
            "ocorrencias": e.ocorrencias,
            "primeira_ocorrencia": e.primeira_ocorrencia.isoformat() if e.primeira_ocorrencia else None,
            "ultima_ocorrencia": e.ultima_ocorrencia.isoformat() if e.ultima_ocorrencia else None,
        },
        EventoWindows,
    )


@router.get("/{computador_id}/processos")
def processos(
    computador_id: int,
    db: Session = Depends(get_db),
    _: object = Depends(admin_ou_tecnico),
) -> dict:
    itens = (
        db.query(Processo)
        .filter(Processo.computador_id == computador_id)
        .order_by(Processo.memoria_bytes.desc())
        .limit(20)
        .all()
    )
    return {
        "itens": [
            {
                "id": p.id,
                "nome": p.nome,
                "pid": p.pid,
                "memoria_bytes": p.memoria_bytes,
                "cpu_percent": p.cpu_percent,
                "coletado_em": p.coletado_em.isoformat() if p.coletado_em else None,
            }
            for p in itens
        ],
        "total": len(itens),
    }


@router.get("/{computador_id}/servicos")
def servicos(
    computador_id: int,
    db: Session = Depends(get_db),
    _: object = Depends(admin_ou_tecnico),
) -> dict:
    itens = (
        db.query(ServicoWindows)
        .filter(ServicoWindows.computador_id == computador_id)
        .order_by(ServicoWindows.nome.asc())
        .all()
    )
    return {
        "itens": [
            {
                "id": s.id,
                "nome": s.nome,
                "nome_amigavel": s.nome_amigavel,
                "estado": s.estado,
                "tipo_inicializacao": s.tipo_inicializacao,
                "critico": s.critico,
            }
            for s in itens
        ],
        "total": len(itens),
    }


@router.get("/{computador_id}/alertas")
def alertas_do_computador(
    computador_id: int,
    db: Session = Depends(get_db),
    _: object = Depends(admin_ou_tecnico),
) -> dict:
    itens = (
        db.query(Alerta)
        .filter(Alerta.computador_id == computador_id)
        .order_by(Alerta.id.desc())
        .limit(100)
        .all()
    )
    return {"itens": [alerta_json(a) for a in itens], "total": len(itens)}
