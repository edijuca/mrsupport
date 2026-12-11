"""Cadastro de clientes/empresas (agrupamento de computadores)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.api.deps import admin_ou_tecnico, usuario_atual
from app.core.database import get_db
from app.models.models import Cliente, Computador
from app.schemas.api import ClienteCreate, ClienteUpdate
from app.services.auditoria import registrar

router = APIRouter(prefix="/clientes", tags=["clientes"])


def _json(c: Cliente, total_computadores: int = 0) -> dict:
    return {
        "id": c.id,
        "nome": c.nome,
        "descricao": c.descricao,
        "ativo": c.ativo,
        "computadores": total_computadores,
        "criado_em": c.criado_em.isoformat() if c.criado_em else None,
    }


@router.get("")
def listar(
    incluir_inativos: bool = False,
    db: Session = Depends(get_db),
    _: object = Depends(admin_ou_tecnico),
) -> dict:
    query = db.query(Cliente)
    if not incluir_inativos:
        query = query.filter(Cliente.ativo.is_(True))
    itens = query.order_by(Cliente.nome.asc()).all()
    totais = {
        cid: total
        for cid, total in db.query(Computador.cliente_id, func.count(Computador.id))
        .group_by(Computador.cliente_id)
        .all()
        if cid is not None
    }
    return {"itens": [_json(c, totais.get(c.id, 0)) for c in itens], "total": len(itens)}


@router.post("", status_code=201)
def criar(
    dados: ClienteCreate,
    request: Request,
    db: Session = Depends(get_db),
    atual: object = Depends(admin_ou_tecnico),
) -> dict:
    if db.query(Cliente).filter(func.lower(Cliente.nome) == dados.nome.strip().lower()).first():
        raise HTTPException(status_code=409, detail="Cliente já cadastrado")
    cliente = Cliente(nome=dados.nome.strip(), descricao=dados.descricao, ativo=True)
    db.add(cliente)
    db.flush()
    registrar(
        db,
        acao="CLIENTE_CRIADO",
        usuario_id=getattr(atual, "id", None),
        alvo_tipo="cliente",
        alvo_id=cliente.id,
        detalhes={"nome": cliente.nome},
        request=request,
    )
    db.commit()
    return _json(cliente)


@router.get("/{cliente_id}")
def detalhe(
    cliente_id: int,
    db: Session = Depends(get_db),
    _: object = Depends(admin_ou_tecnico),
) -> dict:
    cliente = db.get(Cliente, cliente_id)
    if cliente is None:
        raise HTTPException(status_code=404, detail="Cliente não encontrado")
    total = db.query(Computador).filter(Computador.cliente_id == cliente_id).count()
    return _json(cliente, total)


@router.patch("/{cliente_id}")
def editar(
    cliente_id: int,
    dados: ClienteUpdate,
    request: Request,
    db: Session = Depends(get_db),
    atual: object = Depends(admin_ou_tecnico),
) -> dict:
    cliente = db.get(Cliente, cliente_id)
    if cliente is None:
        raise HTTPException(status_code=404, detail="Cliente não encontrado")
    alteracoes = dados.model_dump(exclude_none=True)
    for campo, valor in alteracoes.items():
        setattr(cliente, campo, valor)
    registrar(
        db,
        acao="CLIENTE_ALTERADO",
        usuario_id=getattr(atual, "id", None),
        alvo_tipo="cliente",
        alvo_id=cliente_id,
        detalhes=alteracoes,
        request=request,
    )
    db.commit()
    return _json(cliente)


@router.delete("/{cliente_id}", status_code=204)
def inativar(
    cliente_id: int,
    request: Request,
    db: Session = Depends(get_db),
    atual: object = Depends(admin_ou_tecnico),
) -> None:
    cliente = db.get(Cliente, cliente_id)
    if cliente is None:
        raise HTTPException(status_code=404, detail="Cliente não encontrado")
    cliente.ativo = False
    registrar(
        db,
        acao="CLIENTE_INATIVADO",
        usuario_id=getattr(atual, "id", None),
        alvo_tipo="cliente",
        alvo_id=cliente_id,
        request=request,
    )
    db.commit()
