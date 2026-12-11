"""Rotina de retenção e limpeza controlada (sem remover alertas não resolvidos)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy.orm import Session

from app.models.models import (
    Alerta,
    Auditoria,
    Coleta,
    EventoWindows,
    ManutencaoLog,
    Processo,
    Sessao,
    TokenInstalacao,
)
from app.services.configuracoes import carregar


def executar(db: Session) -> dict[str, Any]:
    agora = datetime.now(timezone.utc)
    config = carregar(db)
    registro = ManutencaoLog(iniciado_em=agora, status="em_execucao", detalhes={})
    db.add(registro)
    db.flush()
    removidos: dict[str, int] = {}

    def apagar(nome: str, query: Any) -> None:
        removidos[nome] = query.delete(synchronize_session=False)

    apagar(
        "coletas",
        db.query(Coleta).filter(
            Coleta.coletado_em < agora - timedelta(days=int(config["retencao_coletas_dias"]))
        ),
    )
    apagar(
        "processos",
        db.query(Processo).filter(
            Processo.coletado_em < agora - timedelta(days=int(config["retencao_processos_dias"]))
        ),
    )
    apagar(
        "eventos",
        db.query(EventoWindows).filter(
            EventoWindows.coletado_em < agora - timedelta(days=int(config["retencao_eventos_dias"]))
        ),
    )
    apagar(
        "auditoria",
        db.query(Auditoria).filter(
            Auditoria.criado_em < agora - timedelta(days=int(config["retencao_auditoria_dias"]))
        ),
    )
    apagar(
        "sessoes_expiradas",
        db.query(Sessao).filter(
            (Sessao.expira_em < agora)
            | ((Sessao.revogado_em.isnot(None)) & (Sessao.revogado_em < agora - timedelta(days=1)))
        ),
    )
    limite_tokens = agora - timedelta(days=30)
    apagar(
        "tokens_instalacao_expirados",
        db.query(TokenInstalacao).filter(
            (TokenInstalacao.expira_em < limite_tokens)
            | (
                (TokenInstalacao.revogado_em.isnot(None))
                & (TokenInstalacao.revogado_em < limite_tokens)
            )
        ),
    )
    apagar(
        "alertas_encerrados",
        db.query(Alerta).filter(
            Alerta.status.in_(["resolvido", "ignorado"]),
            Alerta.atualizado_em
            < agora - timedelta(days=int(config["retencao_alertas_resolvidos_dias"])),
        ),
    )

    fim = datetime.now(timezone.utc)
    registro.finalizado_em = fim
    registro.status = "concluido"
    registro.detalhes = {"removidos": removidos, "config_snapshot": {
        k: config[k] for k in config if k.startswith("retencao_")
    }}
    db.commit()
    return {
        "iniciado_em": agora.isoformat(),
        "finalizado_em": fim.isoformat(),
        "removidos": removidos,
    }
