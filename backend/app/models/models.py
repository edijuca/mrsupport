"""Modelos de dados do Mr.Support (PostgreSQL / SQLAlchemy 2.x)."""

from __future__ import annotations

from sqlalchemy import (
    BigInteger,
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB

from app.core.database import Base

# JSON genérico em SQLite (testes) e JSONB nativo em PostgreSQL (produção).
JsonType = JSON().with_variant(JSONB, "postgresql")


class Cliente(Base):
    __tablename__ = "clientes"

    id = Column(Integer, primary_key=True)
    nome = Column(String(160), nullable=False, unique=True)
    descricao = Column(Text)
    ativo = Column(Boolean, nullable=False, default=True)
    criado_em = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    atualizado_em = Column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )


class Usuario(Base):
    __tablename__ = "usuarios"

    id = Column(Integer, primary_key=True)
    nome = Column(String(160), nullable=False)
    login = Column(String(80), nullable=False, unique=True, index=True)
    email = Column(String(255), unique=True)
    senha_hash = Column(String(100), nullable=False)
    perfil = Column(String(20), nullable=False, default="tecnico")
    ativo = Column(Boolean, nullable=False, default=True)
    ultimo_acesso = Column(DateTime(timezone=True))
    criado_em = Column(DateTime(timezone=True), nullable=False, server_default=func.now())


class Sessao(Base):
    __tablename__ = "sessoes"

    id = Column(Integer, primary_key=True)
    usuario_id = Column(Integer, ForeignKey("usuarios.id", ondelete="CASCADE"), nullable=False)
    jti_hash = Column(String(64), nullable=False, unique=True, index=True)
    criado_em = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    expira_em = Column(DateTime(timezone=True), nullable=False)
    revogado_em = Column(DateTime(timezone=True))
    ip = Column(String(64))
    user_agent = Column(String(512))


class TokenInstalacao(Base):
    __tablename__ = "tokens_instalacao"

    id = Column(Integer, primary_key=True)
    cliente_id = Column(Integer, ForeignKey("clientes.id", ondelete="SET NULL"))
    descricao = Column(String(200))
    token_hash = Column(String(64), nullable=False, unique=True, index=True)
    token_prefixo = Column(String(16), nullable=False)
    criado_por = Column(Integer, ForeignKey("usuarios.id", ondelete="SET NULL"))
    criado_em = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    expira_em = Column(DateTime(timezone=True), nullable=False)
    revogado_em = Column(DateTime(timezone=True))
    usado_em = Column(DateTime(timezone=True))


class Computador(Base):
    __tablename__ = "computadores"

    id = Column(Integer, primary_key=True)
    identidade_chave = Column(String(255), nullable=False, index=True)
    hostname = Column(String(255), nullable=False, index=True)
    nome_amigavel = Column(String(255))
    fabricante = Column(String(160))
    modelo = Column(String(160))
    serial = Column(String(160), index=True)
    sistema_operacional = Column(String(160))
    versao = Column(String(80))
    build = Column(String(80))
    arquitetura = Column(String(40))
    dominio = Column(String(255))
    cpu_modelo = Column(String(255))
    cpu_nucleos = Column(Integer)
    cpu_threads = Column(Integer)
    memoria_total_bytes = Column(BigInteger)
    ultimo_ip = Column(String(64))
    mac_address = Column(String(64))
    status = Column(String(20), nullable=False, default="offline", index=True)
    ultima_comunicacao = Column(DateTime(timezone=True), index=True)
    primeiro_registro = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    atualizado_em = Column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )
    agente_instalado = Column(Boolean, nullable=False, default=False)
    versao_agente = Column(String(40))
    cliente_id = Column(Integer, ForeignKey("clientes.id", ondelete="SET NULL"), index=True)
    localizacao = Column(String(255))
    observacoes = Column(Text)

    __table_args__ = (Index("ix_computadores_hostname_serial", "hostname", "serial"),)


class Agente(Base):
    __tablename__ = "agentes"

    id = Column(Integer, primary_key=True)
    computador_id = Column(Integer, ForeignKey("computadores.id", ondelete="CASCADE"))
    install_token_id = Column(Integer, ForeignKey("tokens_instalacao.id", ondelete="SET NULL"))
    token_hash = Column(String(64), nullable=False, unique=True, index=True)
    token_prefixo = Column(String(16), nullable=False)
    versao = Column(String(40))
    criado_em = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    ultima_comunicacao = Column(DateTime(timezone=True))
    revogado_em = Column(DateTime(timezone=True))


class Coleta(Base):
    __tablename__ = "coletas"

    id = Column(BigInteger().with_variant(Integer, "sqlite"), primary_key=True)
    computador_id = Column(
        Integer, ForeignKey("computadores.id", ondelete="CASCADE"), nullable=False, index=True
    )
    agente_id = Column(Integer, ForeignKey("agentes.id", ondelete="SET NULL"))
    coletado_em = Column(DateTime(timezone=True), nullable=False, index=True)
    recebido_em = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    cpu_percent = Column(Float)
    memoria_total_bytes = Column(BigInteger)
    memoria_utilizada_bytes = Column(BigInteger)
    memoria_livre_bytes = Column(BigInteger)
    memoria_percent = Column(Float)
    uptime_segundos = Column(BigInteger)
    disco_total_bytes = Column(BigInteger)
    disco_livre_bytes = Column(BigInteger)
    disco_livre_percent = Column(Float)
    volumes = Column(JsonType, nullable=False, default=list)
    discos = Column(JsonType, nullable=False, default=list)
    rede = Column(JsonType, nullable=False, default=dict)
    processos = Column(JsonType, nullable=False, default=list)
    servicos = Column(JsonType, nullable=False, default=list)
    temporarios = Column(JsonType, nullable=False, default=list)
    defender = Column(JsonType, nullable=False, default=dict)
    atualizacoes = Column(JsonType, nullable=False, default=list)
    status = Column(String(20), nullable=False, default="coletado")
    dados_adicionais = Column(JsonType, nullable=False, default=dict)


class EventoWindows(Base):
    __tablename__ = "eventos_windows"

    id = Column(BigInteger().with_variant(Integer, "sqlite"), primary_key=True)
    computador_id = Column(
        Integer, ForeignKey("computadores.id", ondelete="CASCADE"), nullable=False, index=True
    )
    log = Column(String(80), nullable=False)
    origem = Column(String(160))
    event_id = Column(Integer, nullable=False)
    nivel = Column(String(20), nullable=False, index=True)
    mensagem = Column(Text)
    event_record_id = Column(String(80))
    hash_evento = Column(String(64), nullable=False)
    ocorrencias = Column(Integer, nullable=False, default=1)
    primeira_ocorrencia = Column(DateTime(timezone=True), nullable=False)
    ultima_ocorrencia = Column(DateTime(timezone=True), nullable=False)
    coletado_em = Column(DateTime(timezone=True), nullable=False, index=True)
    recebido_em = Column(DateTime(timezone=True), nullable=False, server_default=func.now())

    __table_args__ = (
        UniqueConstraint("computador_id", "hash_evento", name="uq_evento_computador_hash"),
    )


class Processo(Base):
    __tablename__ = "processos"

    id = Column(BigInteger().with_variant(Integer, "sqlite"), primary_key=True)
    computador_id = Column(
        Integer, ForeignKey("computadores.id", ondelete="CASCADE"), nullable=False, index=True
    )
    nome = Column(String(255), nullable=False)
    pid = Column(Integer, nullable=False)
    memoria_bytes = Column(BigInteger)
    cpu_percent = Column(Float)
    coletado_em = Column(DateTime(timezone=True), nullable=False, index=True)


class ServicoWindows(Base):
    __tablename__ = "servicos_windows"

    id = Column(BigInteger().with_variant(Integer, "sqlite"), primary_key=True)
    computador_id = Column(
        Integer, ForeignKey("computadores.id", ondelete="CASCADE"), nullable=False, index=True
    )
    nome = Column(String(160), nullable=False)
    nome_amigavel = Column(String(255))
    estado = Column(String(40), nullable=False)
    tipo_inicializacao = Column(String(40))
    critico = Column(Boolean, nullable=False, default=False)
    coletado_em = Column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        UniqueConstraint("computador_id", "nome", name="uq_servico_computador_nome"),
    )


class Alerta(Base):
    __tablename__ = "alertas"

    id = Column(BigInteger().with_variant(Integer, "sqlite"), primary_key=True)
    computador_id = Column(
        Integer, ForeignKey("computadores.id", ondelete="CASCADE"), nullable=False, index=True
    )
    codigo = Column(String(80), nullable=False, index=True)
    categoria = Column(String(40), nullable=False)
    severidade = Column(String(20), nullable=False, index=True)
    titulo = Column(String(255), nullable=False)
    descricao = Column(Text, nullable=False)
    evidencias = Column(JsonType, nullable=False, default=dict)
    causa_provavel = Column(Text)
    recomendacao = Column(Text)
    origem = Column(String(40), nullable=False, default="regra")
    status = Column(String(20), nullable=False, default="aberto", index=True)
    criado_em = Column(DateTime(timezone=True), nullable=False, server_default=func.now(), index=True)
    atualizado_em = Column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )
    resolvido_em = Column(DateTime(timezone=True))
    responsavel = Column(String(160))
    ocorrencias = Column(Integer, nullable=False, default=1)
    chave_dedup = Column(String(128), nullable=False, default="")

    __table_args__ = (
        Index("ix_alertas_dedup", "computador_id", "codigo", "chave_dedup", "status"),
    )


class RegraDiagnostico(Base):
    __tablename__ = "regras_diagnostico"

    codigo = Column(String(80), primary_key=True)
    categoria = Column(String(40), nullable=False)
    severidade = Column(String(20), nullable=False)
    titulo = Column(String(255), nullable=False)
    descricao_template = Column(Text, nullable=False)
    causa_provavel = Column(Text)
    recomendacao = Column(Text)
    parametros = Column(JsonType, nullable=False, default=dict)
    ativa = Column(Boolean, nullable=False, default=True)
    atualizado_em = Column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )


class Configuracao(Base):
    __tablename__ = "configuracoes"

    chave = Column(String(80), primary_key=True)
    valor = Column(JsonType, nullable=False)
    descricao = Column(String(255))
    atualizado_em = Column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )


class Auditoria(Base):
    __tablename__ = "auditoria"

    id = Column(BigInteger().with_variant(Integer, "sqlite"), primary_key=True)
    usuario_id = Column(Integer, ForeignKey("usuarios.id", ondelete="SET NULL"))
    acao = Column(String(80), nullable=False, index=True)
    alvo_tipo = Column(String(80))
    alvo_id = Column(String(80))
    detalhes = Column(JsonType, nullable=False, default=dict)
    ip = Column(String(64))
    user_agent = Column(String(512))
    criado_em = Column(DateTime(timezone=True), nullable=False, server_default=func.now(), index=True)


class ManutencaoLog(Base):
    __tablename__ = "manutencao_log"

    id = Column(Integer, primary_key=True)
    iniciado_em = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    finalizado_em = Column(DateTime(timezone=True))
    status = Column(String(20), nullable=False, default="em_execucao")
    detalhes = Column(JsonType, nullable=False, default=dict)
