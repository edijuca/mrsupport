"""Criação inicial do schema e carga das regras/configurações padrão.

Revision ID: 0001_initial
Revises:
Create Date: 2026-11-30
"""

from __future__ import annotations

import json
from typing import Sequence, Union

from alembic import op
from sqlalchemy import text

from app.core.database import Base
from app.models import models  # noqa: F401
from app.services.configuracoes import PADROES
from app.services.diagnostico import PADRAO_REGRAS

revision: str = "0001_initial"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Criação não destrutiva: apenas tabelas que ainda não existem.
    Base.metadata.create_all(bind=op.get_bind())
    conexao = op.get_bind()

    # Inserção idempotente: não sobrescreve ajustes já realizados pelo administrador.
    for chave, valor in PADROES.items():
        conexao.execute(
            text(
                "INSERT INTO configuracoes (chave, valor, descricao) "
                "VALUES (:chave, CAST(:valor AS jsonb), :descricao) "
                "ON CONFLICT (chave) DO NOTHING"
            ),
            {
                "chave": chave,
                "valor": json.dumps({"valor": valor}),
                "descricao": chave.replace("_", " "),
            },
        )
    for codigo, regra in PADRAO_REGRAS.items():
        conexao.execute(
            text(
                "INSERT INTO regras_diagnostico "
                "(codigo, categoria, severidade, titulo, descricao_template, causa_provavel, "
                "recomendacao, parametros, ativa) "
                "VALUES (:codigo, :categoria, :severidade, :titulo, :descricao, :causa, "
                ":recomendacao, CAST(:parametros AS jsonb), true) "
                "ON CONFLICT (codigo) DO NOTHING"
            ),
            {
                "codigo": codigo,
                "categoria": regra["categoria"],
                "severidade": regra["severidade"],
                "titulo": regra["titulo"],
                "descricao": regra["descricao"],
                "causa": regra["causa"],
                "recomendacao": regra["recomendacao"],
                "parametros": "{}",
            },
        )


def downgrade() -> None:
    Base.metadata.drop_all(bind=op.get_bind())
