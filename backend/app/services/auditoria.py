"""Registro centralizado de auditoria de ações administrativas."""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from app.models.models import Auditoria


def registrar(
    db: Session,
    *,
    acao: str,
    usuario_id: int | None = None,
    alvo_tipo: str | None = None,
    alvo_id: Any | None = None,
    detalhes: dict[str, Any] | None = None,
    request: Any | None = None,
    commit: bool = False,
) -> Auditoria:
    ip = None
    user_agent = None
    if request is not None:
        ip = request.client.host if request.client else None
        user_agent = request.headers.get("user-agent", "")[:512]
    registro = Auditoria(
        usuario_id=usuario_id,
        acao=acao,
        alvo_tipo=alvo_tipo,
        alvo_id=str(alvo_id) if alvo_id is not None else None,
        detalhes=detalhes or {},
        ip=ip,
        user_agent=user_agent,
    )
    db.add(registro)
    if commit:
        db.commit()
    else:
        db.flush()
    return registro
