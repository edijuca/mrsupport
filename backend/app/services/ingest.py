"""Processamento transacional da coleta enviada pelo agente."""

from __future__ import annotations

import hashlib
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy.orm import Session

from app.models.models import (
    Agente,
    Alerta,
    Coleta,
    Computador,
    EventoWindows,
    Processo,
    RegraDiagnostico,
    ServicoWindows,
)
from app.schemas.agent import PayloadIngest
from app.services import diagnostico as motor
from app.services.configuracoes import carregar
from app.services.identidade import resolver


def garantir_utc(valor: datetime | None) -> datetime:
    if valor is None:
        return datetime.now(timezone.utc)
    if valor.tzinfo is None:
        return valor.replace(tzinfo=timezone.utc)
    return valor.astimezone(timezone.utc)


def hash_evento(log: str, origem: str | None, event_id: int, record: str | None,
                timestamp: datetime, mensagem: str | None) -> str:
    base = "|".join(
        [log, origem or "", str(event_id), record or "", timestamp.isoformat(), mensagem or ""]
    )
    return hashlib.sha256(base.encode("utf-8")).hexdigest()


def _aplicar_alertas(
    db: Session, computador: Computador, diagnosticos: list[motor.Diagnostico], agora: datetime
) -> int:
    criados = 0
    janela = agora - timedelta(hours=24)
    for d in diagnosticos:
        item = d.para_dict()
        chave = f"{d.codigo}|{d.chave_dedup}"
        existente = (
            db.query(Alerta)
            .filter(
                Alerta.computador_id == computador.id,
                Alerta.codigo == d.codigo,
                Alerta.chave_dedup == d.chave_dedup,
                Alerta.status.in_(["aberto", "em_analise"]),
                Alerta.criado_em >= janela,
            )
            .order_by(Alerta.id.desc())
            .first()
        )
        if existente is not None:
            existente.ocorrencias += 1
            existente.evidencias = item["evidencias"]
            existente.descricao = item["descricao"]
            existente.atualizado_em = agora
            continue
        db.add(
            Alerta(
                computador_id=computador.id,
                codigo=d.codigo,
                categoria=d.categoria,
                severidade=d.severidade,
                titulo=d.titulo,
                descricao=d.descricao,
                evidencias=item["evidencias"],
                causa_provavel=item["causa_provavel"] or None,
                recomendacao=item["recomendacao"] or None,
                origem="regra",
                status="aberto",
                ocorrencias=1,
                chave_dedup=d.chave_dedup,
            )
        )
        criados += 1
    return criados


def processar(db: Session, agente: Agente, payload: PayloadIngest) -> dict[str, Any]:
    agora = datetime.now(timezone.utc)
    coletado_em = garantir_utc(payload.coletado_em)
    config = carregar(db)
    regras = {r.codigo: r for r in db.query(RegraDiagnostico).all() if r.ativa}

    computador, criado, mudancas = resolver(db, payload.sistema, agente)

    historico = (
        db.query(Coleta)
        .filter(Coleta.computador_id == computador.id)
        .order_by(Coleta.coletado_em.desc())
        .limit(10)
        .all()[::-1]
    )
    anterior = historico[-1] if historico else None

    volumes = [v.model_dump(mode="json") for v in payload.volumes]
    rede_json = payload.rede.model_dump(mode="json") if payload.rede else {}
    total = sum(v.capacidade_bytes or 0 for v in payload.volumes)
    livre = sum(v.espaco_livre_bytes or 0 for v in payload.volumes)
    pct_livre = round(100 * livre / total, 2) if total else None

    coleta = Coleta(
        computador_id=computador.id,
        agente_id=agente.id,
        coletado_em=coletado_em,
        recebido_em=agora,
        cpu_percent=payload.cpu.utilizacao_percent if payload.cpu else None,
        memoria_total_bytes=payload.memoria.total_bytes if payload.memoria else None,
        memoria_utilizada_bytes=payload.memoria.utilizada_bytes if payload.memoria else None,
        memoria_livre_bytes=payload.memoria.livre_bytes if payload.memoria else None,
        memoria_percent=payload.memoria.percentual_utilizada if payload.memoria else None,
        uptime_segundos=payload.sistema.uptime_segundos,
        disco_total_bytes=total or None,
        disco_livre_bytes=livre or None,
        disco_livre_percent=pct_livre,
        volumes=volumes,
        discos=[d.model_dump(mode="json") for d in payload.discos_fisicos],
        rede=rede_json,
        processos=[p.model_dump(mode="json") for p in payload.processos],
        servicos=[s.model_dump(mode="json") for s in payload.servicos],
        temporarios=[t.model_dump(mode="json") for t in payload.temporarios],
        defender=payload.defender.model_dump(mode="json") if payload.defender else {},
        atualizacoes=[a.model_dump(mode="json") for a in payload.atualizacoes],
        status="coletado",
        dados_adicionais=payload.dados_adicionais,
    )
    db.add(coleta)
    db.flush()

    # Eventos: deduplicação por hash e contagem de recorrência.
    eventos_novos = 0
    ocorrencias_eventos: dict[str, int] = {}
    for ev in payload.eventos:
        ts = garantir_utc(ev.timestamp)
        chave_hash = hash_evento(ev.log, ev.origem, ev.event_id, ev.event_record_id, ts, ev.mensagem)
        chave_agrupamento = f"{ev.log}:{ev.origem}:{ev.event_id}:{ev.event_record_id or ''}"
        existente = (
            db.query(EventoWindows)
            .filter(EventoWindows.computador_id == computador.id, EventoWindows.hash_evento == chave_hash)
            .first()
        )
        if existente:
            existente.ocorrencias += 1
            existente.ultima_ocorrencia = ts
            ocorrencias_eventos[chave_agrupamento] = (
                ocorrencias_eventos.get(chave_agrupamento, 0) + existente.ocorrencias
            )
        else:
            db.add(
                EventoWindows(
                    computador_id=computador.id,
                    log=ev.log,
                    origem=ev.origem,
                    event_id=ev.event_id,
                    nivel=ev.nivel,
                    mensagem=ev.mensagem,
                    event_record_id=ev.event_record_id,
                    hash_evento=chave_hash,
                    ocorrencias=1,
                    primeira_ocorrencia=ts,
                    ultima_ocorrencia=ts,
                    coletado_em=ts,
                )
            )
            eventos_novos += 1
            ocorrencias_eventos[chave_agrupamento] = ocorrencias_eventos.get(chave_agrupamento, 0) + 1

    # Processos e serviços representam o estado atual: substituir a cada coleta.
    db.query(Processo).filter(Processo.computador_id == computador.id).delete(synchronize_session=False)
    db.flush()
    for proc in payload.processos[:10]:
        db.add(
            Processo(
                computador_id=computador.id,
                nome=proc.nome,
                pid=proc.pid,
                memoria_bytes=proc.memoria_bytes,
                cpu_percent=proc.cpu_percent,
                coletado_em=coletado_em,
            )
        )
    db.query(ServicoWindows).filter(ServicoWindows.computador_id == computador.id).delete(
        synchronize_session=False
    )
    db.flush()
    for serv in payload.servicos:
        db.add(
            ServicoWindows(
                computador_id=computador.id,
                nome=serv.nome,
                nome_amigavel=serv.nome_amigavel,
                estado=serv.estado,
                tipo_inicializacao=serv.tipo_inicializacao,
                critico=serv.critico,
                coletado_em=coletado_em,
            )
        )

    diagnosticos = motor.analisar(
        payload, anterior, historico, regras, config, ocorrencias_eventos
    )
    alertas_criados = _aplicar_alertas(db, computador, diagnosticos, agora)

    # Atualização do inventário do computador e do agente.
    if payload.cpu:
        computador.cpu_modelo = payload.cpu.modelo or computador.cpu_modelo
        computador.cpu_nucleos = payload.cpu.nucleos if payload.cpu.nucleos is not None else computador.cpu_nucleos
        computador.cpu_threads = payload.cpu.threads if payload.cpu.threads is not None else computador.cpu_threads
    if payload.memoria and payload.memoria.total_bytes:
        computador.memoria_total_bytes = payload.memoria.total_bytes
    if rede_json.get("ip"):
        computador.ultimo_ip = rede_json["ip"]
    if rede_json.get("mac"):
        computador.mac_address = rede_json["mac"]
    computador.ultima_comunicacao = agora
    computador.atualizado_em = agora
    if payload.dados_adicionais.get("teste"):
        computador.status = "offline"
    agente.ultima_comunicacao = agora
    if payload.agente and payload.agente.versao:
        agente.versao = payload.agente.versao
        computador.versao_agente = payload.agente.versao
    db.flush()

    if mudancas:
        from app.services.auditoria import registrar

        registrar(
            db,
            acao="IDENTIDADE_COMPUTADOR_ALTERADA",
            alvo_tipo="computador",
            alvo_id=computador.id,
            detalhes={"mudancas": mudancas},
        )

    db.commit()
    return {
        "recebido": True,
        "computador_id": computador.id,
        "coleta_id": coleta.id,
        "alertas_criados": alertas_criados,
        "eventos_novos": eventos_novos,
        "servidor_em": agora.isoformat(),
        "computador_criado": criado,
    }
