"""Resolução de identidade de computadores (hostname/serial podem mudar)."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.models.models import Agente, Computador
from app.schemas.agent import SistemaSchema


def chave_identidade(sistema: SistemaSchema) -> str:
    serial = (sistema.serial or "").strip().upper()
    host = (sistema.hostname or "").strip().upper()
    if serial:
        return f"SERIAL:{serial}"
    return f"HOST:{host}|{(sistema.fabricante or '').upper()}|{(sistema.modelo or '').upper()}"


def resolver(
    db: Session, sistema: SistemaSchema, agente: Agente | None = None
) -> tuple[Computador, bool, list[str]]:
    """Retorna (computador, foi_criado, mudancas)."""
    mudancas: list[str] = []
    candidato: Computador | None = None

    if agente is not None and agente.computador_id:
        candidato = db.get(Computador, agente.computador_id)
    if candidato is None and sistema.serial:
        candidato = (
            db.query(Computador)
            .filter(Computador.serial == sistema.serial.strip())
            .order_by(Computador.id.asc())
            .first()
        )
    if candidato is None:
        candidato = (
            db.query(Computador)
            .filter(Computador.hostname == sistema.hostname.strip())
            .order_by(Computador.id.asc())
            .first()
        )

    criado = candidato is None
    if criado:
        candidato = Computador(
            identidade_chave=chave_identidade(sistema),
            hostname=sistema.hostname.strip(),
            serial=(sistema.serial or "").strip() or None,
            fabricante=sistema.fabricante,
            modelo=sistema.modelo,
            sistema_operacional=sistema.sistema_operacional,
            versao=sistema.versao,
            build=sistema.build,
            arquitetura=sistema.arquitetura,
            dominio=sistema.dominio,
            nome_amigavel=sistema.nome_amigavel,
            agente_instalado=True,
            versao_agente=None,
            status="online",
        )
        db.add(candidato)
        db.flush()
        return candidato, True, ["criado"]

    # Atualiza atributos de inventário e registra mudanças de identidade.
    if sistema.serial and candidato.serial != sistema.serial.strip():
        mudancas.append(f"serial:{candidato.serial or 'vazio'}->{sistema.serial.strip()}")
        candidato.serial = sistema.serial.strip()
    if candidato.hostname != sistema.hostname.strip():
        mudancas.append(f"hostname:{candidato.hostname}->{sistema.hostname.strip()}")
        candidato.hostname = sistema.hostname.strip()
    candidato.identidade_chave = chave_identidade(sistema)
    for campo in ("fabricante", "modelo", "sistema_operacional", "versao", "build", "arquitetura", "dominio"):
        valor = getattr(sistema, campo)
        if valor and getattr(candidato, campo) != valor:
            setattr(candidato, campo, valor)
    if sistema.nome_amigavel and not candidato.nome_amigavel:
        candidato.nome_amigavel = sistema.nome_amigavel
    if agente is not None and agente.versao:
        candidato.versao_agente = agente.versao
    candidato.agente_instalado = True
    candidato.status = "online"
    db.flush()
    return candidato, False, mudancas
