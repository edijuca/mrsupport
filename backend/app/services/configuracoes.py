"""Leitura/escrita das configurações persistidas (não usar variáveis de ambiente para limites)."""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from app.models.models import Configuracao

PADROES: dict[str, Any] = {
    "online_minutos": 10,
    "intervalo_coleta_segundos": 300,
    "limite_cpu_atencao": 90,
    "limite_cpu_critico": 95,
    "cpu_coletas_consecutivas": 3,
    "limite_ram_atencao": 90,
    "limite_ram_critico": 95,
    "disco_atencao_percent": 20,
    "disco_baixo_percent": 10,
    "disco_critico_percent": 5,
    "disco_reducao_anormal_pp": 10,
    "evento_recorrencia_min": 3,
    "defender_dias_assinaturas": 7,
    "temporarios_limite_bytes": 2 * 1024**3,
    "retencao_coletas_dias": 90,
    "retencao_processos_dias": 7,
    "retencao_eventos_dias": 90,
    "retencao_auditoria_dias": 180,
    "retencao_alertas_resolvidos_dias": 180,
    "max_payload_bytes": 2 * 1024 * 1024,
    "rate_agent_por_minuto": 20,
    "rate_login_por_minuto": 10,
}

TIPOS: dict[str, type] = {
    chave: type(valor) for chave, valor in PADROES.items()
}

SOMENTE_LEITURA = {"max_payload_bytes", "rate_agent_por_minuto", "rate_login_por_minuto"}


def carregar(db: Session) -> dict[str, Any]:
    valores = dict(PADROES)
    for linha in db.query(Configuracao).all():
        if linha.chave in valores and isinstance(linha.valor, dict) and "valor" in linha.valor:
            valores[linha.chave] = linha.valor["valor"]
    return valores


def obter(db: Session, chave: str) -> Any:
    return carregar(db).get(chave)


def atualizar(db: Session, valores: dict[str, Any]) -> list[str]:
    alteradas: list[str] = []
    atuais = carregar(db)
    for chave, valor in valores.items():
        if chave not in PADROES or chave in SOMENTE_LEITURA:
            continue
        tipo = TIPOS[chave]
        if tipo is bool:
            if not isinstance(valor, bool):
                continue
        else:
            if isinstance(valor, bool) or not isinstance(valor, (int, float)):
                continue
            if tipo is int and float(valor) != int(valor):
                continue
            valor = tipo(valor)
        linha = db.get(Configuracao, chave)
        if linha is None:
            linha = Configuracao(chave=chave, valor={"valor": valor})
            db.add(linha)
        else:
            linha.valor = {"valor": valor}
        if atuais.get(chave) != valor:
            alteradas.append(chave)
    db.flush()
    return alteradas
