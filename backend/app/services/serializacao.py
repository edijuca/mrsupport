"""Serializadores compartilhados entre endpoints (evita duplicação)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Iterable

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.models import Alerta, Cliente, Coleta, Computador
from app.services.configuracoes import carregar


def contadores_alertas(db: Session, ids: Iterable[int]) -> dict[int, dict[str, int]]:
    ids = list(ids)
    if not ids:
        return {}
    linhas = (
        db.query(
            Alerta.computador_id,
            func.count(Alerta.id).label("total"),
            func.count().filter(Alerta.severidade == "critico").label("criticos"),
        )
        .filter(
            Alerta.computador_id.in_(ids),
            Alerta.status.in_(["aberto", "em_analise"]),
        )
        .group_by(Alerta.computador_id)
        .all()
    )
    return {int(cid): {"total": int(total), "criticos": int(criticos)} for cid, total, criticos in linhas}


def status_efetivo(
    ultima_comunicacao: datetime | None, config: dict[str, Any], alertas: dict[str, int]
) -> str:
    agora = datetime.now(timezone.utc)
    if ultima_comunicacao is None:
        return "offline"
    if ultima_comunicacao.tzinfo is None:
        ultima_comunicacao = ultima_comunicacao.replace(tzinfo=timezone.utc)
    janela = timedelta(minutes=int(config["online_minutos"]))
    if agora - ultima_comunicacao > janela:
        return "offline"
    if alertas.get("criticos", 0) > 0:
        return "critico"
    if alertas.get("total", 0) > 0:
        return "atencao"
    return "online"


def computador_json(
    db: Session, c: Computador, config: dict[str, Any], contadores: dict[str, int] | None = None
) -> dict:
    if contadores is None:
        contadores = contadores_alertas(db, [c.id]).get(c.id, {"total": 0, "criticos": 0})
    cliente = db.get(Cliente, c.cliente_id) if c.cliente_id else None
    return {
        "id": c.id,
        "hostname": c.hostname,
        "nome_amigavel": c.nome_amigavel,
        "cliente_id": c.cliente_id,
        "cliente": cliente.nome if cliente else None,
        "fabricante": c.fabricante,
        "modelo": c.modelo,
        "serial": c.serial,
        "sistema_operacional": c.sistema_operacional,
        "versao": c.versao,
        "build": c.build,
        "arquitetura": c.arquitetura,
        "dominio": c.dominio,
        "cpu_modelo": c.cpu_modelo,
        "cpu_nucleos": c.cpu_nucleos,
        "cpu_threads": c.cpu_threads,
        "memoria_total_bytes": c.memoria_total_bytes,
        "ultimo_ip": c.ultimo_ip,
        "mac_address": c.mac_address,
        "status": status_efetivo(c.ultima_comunicacao, config, contadores),
        "ultima_comunicacao": c.ultima_comunicacao.isoformat() if c.ultima_comunicacao else None,
        "primeiro_registro": c.primeiro_registro.isoformat() if c.primeiro_registro else None,
        "agente_instalado": c.agente_instalado,
        "versao_agente": c.versao_agente,
        "localizacao": c.localizacao,
        "observacoes": c.observacoes,
        "alertas_ativos": contadores.get("total", 0),
        "alertas_criticos": contadores.get("criticos", 0),
    }


def coleta_json(c: Coleta) -> dict:
    return {
        "id": c.id,
        "coletado_em": c.coletado_em.isoformat() if c.coletado_em else None,
        "recebido_em": c.recebido_em.isoformat() if c.recebido_em else None,
        "cpu_percent": c.cpu_percent,
        "memoria_percent": c.memoria_percent,
        "memoria_total_bytes": c.memoria_total_bytes,
        "memoria_utilizada_bytes": c.memoria_utilizada_bytes,
        "memoria_livre_bytes": c.memoria_livre_bytes,
        "uptime_segundos": c.uptime_segundos,
        "disco_livre_percent": c.disco_livre_percent,
        "volumes": c.volumes,
        "discos": c.discos,
        "rede": c.rede,
        "processos": c.processos,
        "servicos": c.servicos,
        "temporarios": c.temporarios,
        "defender": c.defender,
        "atualizacoes": c.atualizacoes,
        "dados_adicionais": c.dados_adicionais,
    }


def alerta_json(a: Alerta) -> dict:
    return {
        "id": a.id,
        "computador_id": a.computador_id,
        "codigo": a.codigo,
        "categoria": a.categoria,
        "severidade": a.severidade,
        "titulo": a.titulo,
        "descricao": a.descricao,
        "evidencias": a.evidencias,
        "causa_provavel": a.causa_provavel,
        "recomendacao": a.recomendacao,
        "origem": a.origem,
        "status": a.status,
        "ocorrencias": a.ocorrencias,
        "responsavel": a.responsavel,
        "criado_em": a.criado_em.isoformat() if a.criado_em else None,
        "atualizado_em": a.atualizado_em.isoformat() if a.atualizado_em else None,
        "resolvido_em": a.resolvido_em.isoformat() if a.resolvido_em else None,
    }
