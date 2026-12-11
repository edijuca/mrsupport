"""Utilitários de data/hora para lidar com colunas DateTime entre SQLite e PostgreSQL."""

from __future__ import annotations

from datetime import datetime, timezone


def utc(valor: datetime | None) -> datetime | None:
    """Retorna o valor como datetime *aware* em UTC.

    O PostgreSQL devolve datetimes com fuso; o SQLite devolve valores *naive*.
    Normalizar aqui evita TypeError ao comparar com ``datetime.now(timezone.utc)``.
    """
    if valor is None:
        return None
    if valor.tzinfo is None:
        return valor.replace(tzinfo=timezone.utc)
    return valor.astimezone(timezone.utc)
