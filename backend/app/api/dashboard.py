"""Indicadores e séries temporais do painel."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.api.deps import admin_ou_tecnico
from app.core.database import get_db
from app.models.models import Alerta, Coleta, Computador
from app.services.configuracoes import carregar
from app.services.serializacao import contadores_alertas, status_efetivo

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/resumo")
def resumo(
    db: Session = Depends(get_db), _: object = Depends(admin_ou_tecnico)
) -> dict:
    config = carregar(db)
    computadores = db.query(Computador).all()
    contadores = contadores_alertas(db, [c.id for c in computadores])
    status_contagem = {"online": 0, "offline": 0, "atencao": 0, "critico": 0}
    for c in computadores:
        status = status_efetivo(
            c.ultima_comunicacao, config, contadores.get(c.id, {"total": 0, "criticos": 0})
        )
        status_contagem[status] += 1

    abertos = (
        db.query(Alerta)
        .filter(Alerta.status.in_(["aberto", "em_analise"]))
        .order_by(Alerta.id.desc())
        .all()
    )
    criticos = sum(1 for a in abertos if a.severidade == "critico")

    desde = datetime.now(timezone.utc) - timedelta(hours=24)
    medias = (
        db.query(func.avg(Coleta.cpu_percent), func.avg(Coleta.memoria_percent))
        .filter(Coleta.coletado_em >= desde)
        .one()
    )
    discos_criticos = (
        db.query(func.count(Coleta.id))
        .filter(Coleta.coletado_em >= desde, Coleta.disco_livre_percent < 10)
        .scalar()
        or 0
    )
    hostnames = {c.id: c.hostname for c in computadores}
    return {
        "total_computadores": len(computadores),
        "online": status_contagem["online"],
        "offline": status_contagem["offline"],
        "atencao": status_contagem["atencao"],
        "critico": status_contagem["critico"],
        "alertas_abertos": len(abertos),
        "alertas_criticos": criticos,
        "cpu_media": round(float(medias[0]), 1) if medias[0] is not None else None,
        "ram_media": round(float(medias[1]), 1) if medias[1] is not None else None,
        "discos_criticos": int(discos_criticos),
        "ultimas_ocorrencias": [
            {
                "id": a.id,
                "hostname": hostnames.get(a.computador_id),
                "computador_id": a.computador_id,
                "titulo": a.titulo,
                "severidade": a.severidade,
                "status": a.status,
                "criado_em": a.criado_em.isoformat() if a.criado_em else None,
            }
            for a in abertos[:10]
        ],
    }


@router.get("/series")
def series(
    horas: int = Query(default=24, ge=1, le=24 * 30),
    metrica: str = Query(default="cpu", pattern="^(cpu|ram|disco|alertas|computadores)$"),
    db: Session = Depends(get_db),
    _: object = Depends(admin_ou_tecnico),
) -> dict:
    agora = datetime.now(timezone.utc)
    desde = agora - timedelta(hours=horas)
    passo = timedelta(hours=1) if horas <= 48 else timedelta(days=1)

    def inicio_bucket(ts: datetime) -> datetime:
        ts = ts if ts.tzinfo else ts.replace(tzinfo=timezone.utc)
        if passo == timedelta(hours=1):
            return ts.replace(minute=0, second=0, microsecond=0)
        return ts.replace(hour=0, minute=0, second=0, microsecond=0)

    buckets: dict[datetime, list[float]] = {}

    if metrica in ("cpu", "ram", "disco"):
        if metrica == "cpu":
            coluna = Coleta.cpu_percent
        elif metrica == "ram":
            coluna = Coleta.memoria_percent
        else:
            coluna = Coleta.disco_livre_percent
        linhas = (
            db.query(Coleta.coletado_em, coluna)
            .filter(Coleta.coletado_em >= desde, coluna.isnot(None))
            .all()
        )
        for ts, valor in linhas:
            v = float(valor)
            if metrica == "disco":
                v = 100.0 - v  # converter livre em uso
            buckets.setdefault(inicio_bucket(ts), []).append(v)
        unidade = "%"
    elif metrica == "alertas":
        trunc = "hour" if passo == timedelta(hours=1) else "day"
        linhas = (
            db.query(func.date_trunc(trunc, Alerta.criado_em), func.count(Alerta.id))
            .filter(Alerta.criado_em >= desde)
            .group_by(func.date_trunc(trunc, Alerta.criado_em))
            .all()
        )
        for ts, total in linhas:
            buckets[inicio_bucket(ts)] = [float(total)]
        unidade = "alertas"
    else:
        trunc = "hour" if passo == timedelta(hours=1) else "day"
        linhas = (
            db.query(
                func.date_trunc(trunc, Coleta.coletado_em),
                func.count(func.distinct(Coleta.computador_id)),
            )
            .filter(Coleta.coletado_em >= desde)
            .group_by(func.date_trunc(trunc, Coleta.coletado_em))
            .all()
        )
        for ts, total in linhas:
            buckets[inicio_bucket(ts)] = [float(total)]
        unidade = "computadores"

    atual = inicio_bucket(desde)
    pontos = []
    while atual <= inicio_bucket(agora):
        valores = buckets.get(atual, [])
        valor = round(sum(valores) / len(valores), 2) if valores else 0
        rotulo = atual.strftime("%H:%M") if passo == timedelta(hours=1) else atual.strftime("%d/%m")
        pontos.append({"rotulo": rotulo, "valor": valor})
        atual += passo
    return {"metrica": metrica, "unidade": unidade, "horas": horas, "pontos": pontos}
