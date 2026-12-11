"""Endpoints exclusivos dos agentes Windows (enroll e ingest)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.api.deps import agente_atual
from app.core.database import get_db
from app.core.datas import utc
from app.core.security import gerar_token, hash_token, prefixo_token
from app.models.models import Agente, Computador, TokenInstalacao
from app.schemas.agent import PayloadEnroll, PayloadIngest
from app.services import ingest as servico_ingest
from app.services.auditoria import registrar
from app.services.configuracoes import carregar
from app.services.identidade import resolver

router = APIRouter(prefix="/agent", tags=["agente windows"])


@router.post("/enroll")
def enroll(
    payload: PayloadEnroll,
    request: Request,
    db: Session = Depends(get_db),
    x_mrsupport_install_token: str | None = Header(default=None, alias="X-MrSupport-Install-Token"),
) -> dict:
    if not x_mrsupport_install_token:
        raise HTTPException(status_code=401, detail="Token de instalação necessário")
    token_hash = hash_token(x_mrsupport_install_token)
    instalacao = (
        db.query(TokenInstalacao)
        .filter(TokenInstalacao.token_hash == token_hash)
        .first()
    )
    agora = datetime.now(timezone.utc)
    if (
        instalacao is None
        or instalacao.revogado_em is not None
        or utc(instalacao.expira_em) < agora
    ):
        raise HTTPException(status_code=401, detail="Token de instalação inválido, revogado ou expirado")

    versao = payload.agente.versao if payload.agente else None
    computador, criado, mudancas = resolver(db, payload.sistema, None)
    if instalacao.cliente_id:
        computador.cliente_id = instalacao.cliente_id
    computador.agente_instalado = True
    computador.versao_agente = versao

    token_agente = gerar_token("msa")
    agente = Agente(
        computador_id=computador.id,
        install_token_id=instalacao.id,
        token_hash=hash_token(token_agente),
        token_prefixo=prefixo_token(token_agente),
        versao=versao,
        criado_em=agora,
        ultima_comunicacao=agora,
    )
    db.add(agente)
    instalacao.usado_em = agora
    registrar(
        db,
        acao="AGENTE_CADASTRADO",
        alvo_tipo="agente",
        alvo_id=agente.id,
        detalhes={"computador_id": computador.id, "hostname": payload.sistema.hostname, "criado": criado},
        request=request,
    )
    db.commit()
    config = carregar(db)
    return {
        "agent_id": agente.id,
        "computador_id": computador.id,
        "token": token_agente,
        "intervalo_coleta_segundos": int(config["intervalo_coleta_segundos"]),
        "hostname": computador.hostname,
        "criado": criado,
    }


@router.post("/ingest")
def ingest(
    payload: PayloadIngest,
    request: Request,
    db: Session = Depends(get_db),
    agente: Agente = Depends(agente_atual),
) -> dict:
    if agente.computador_id is None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Agente sem computador vinculado")
    try:
        return servico_ingest.processar(db, agente, payload)
    except Exception:
        db.rollback()
        raise
