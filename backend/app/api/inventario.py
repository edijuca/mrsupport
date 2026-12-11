"""Visão agregada do inventário."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.api.deps import admin_ou_tecnico
from app.core.database import get_db
from app.models.models import Cliente, Computador

router = APIRouter(prefix="/inventario", tags=["inventário"])


def _contar(campo) -> list[dict]:
    return [{"nome": nome or "Não informado", "total": int(total)} for nome, total in campo]


@router.get("/resumo")
def resumo(
    db: Session = Depends(get_db), _: object = Depends(admin_ou_tecnico)
) -> dict:
    fabricantes = (
        db.query(Computador.fabricante, func.count(Computador.id))
        .group_by(Computador.fabricante)
        .order_by(func.count(Computador.id).desc())
        .all()
    )
    sistemas = (
        db.query(Computador.sistema_operacional, func.count(Computador.id))
        .group_by(Computador.sistema_operacional)
        .order_by(func.count(Computador.id).desc())
        .all()
    )
    clientes = (
        db.query(Cliente.nome, func.count(Computador.id))
        .join(Computador, Computador.cliente_id == Cliente.id, isouter=True)
        .group_by(Cliente.id, Cliente.nome)
        .order_by(func.count(Computador.id).desc())
        .all()
    )
    return {
        "total_computadores": db.query(Computador).count(),
        "por_fabricante": _contar(fabricantes),
        "por_sistema_operacional": _contar(sistemas),
        "por_cliente": [{"nome": nome, "total": int(total)} for nome, total in clientes],
        "sem_cliente": db.query(Computador).filter(Computador.cliente_id.is_(None)).count(),
    }
