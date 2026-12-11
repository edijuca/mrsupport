"""Schemas de validação dos payloads enviados pelo agente Windows."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator


ConfigExtra = ConfigDict(extra="ignore")


class SistemaSchema(BaseModel):
    model_config = ConfigExtra

    hostname: str = Field(min_length=1, max_length=255)
    nome_amigavel: str | None = Field(default=None, max_length=255)
    fabricante: str | None = Field(default=None, max_length=160)
    modelo: str | None = Field(default=None, max_length=160)
    serial: str | None = Field(default=None, max_length=160)
    sistema_operacional: str | None = Field(default=None, max_length=160)
    versao: str | None = Field(default=None, max_length=80)
    build: str | None = Field(default=None, max_length=80)
    arquitetura: str | None = Field(default=None, max_length=40)
    dominio: str | None = Field(default=None, max_length=255)
    usuario_execucao: str | None = Field(default=None, max_length=160)
    uptime_segundos: int | None = Field(default=None, ge=0)
    ultima_inicializacao: datetime | None = None

    @field_validator("hostname")
    @classmethod
    def hostname_sem_espacos(cls, valor: str) -> str:
        valor = valor.strip()
        if not valor:
            raise ValueError("hostname não pode ser vazio")
        return valor


class AgenteInfoSchema(BaseModel):
    model_config = ConfigExtra

    versao: str | None = Field(default=None, max_length=40)
    hostname: str | None = Field(default=None, max_length=255)


class CpuSchema(BaseModel):
    model_config = ConfigExtra

    modelo: str | None = Field(default=None, max_length=255)
    nucleos: int | None = Field(default=None, ge=0, le=1024)
    threads: int | None = Field(default=None, ge=0, le=4096)
    utilizacao_percent: float | None = Field(default=None, ge=0, le=100)


class MemoriaSchema(BaseModel):
    model_config = ConfigExtra

    total_bytes: int | None = Field(default=None, ge=0)
    utilizada_bytes: int | None = Field(default=None, ge=0)
    livre_bytes: int | None = Field(default=None, ge=0)
    percentual_utilizada: float | None = Field(default=None, ge=0, le=100)


class DiscoFisicoSchema(BaseModel):
    model_config = ConfigExtra

    modelo: str | None = Field(default=None, max_length=255)
    capacidade_bytes: int | None = Field(default=None, ge=0)
    status_saude: str | None = Field(default=None, max_length=80)
    midia_tipo: str | None = Field(default=None, max_length=40)


class VolumeSchema(BaseModel):
    model_config = ConfigExtra

    unidade: str = Field(min_length=1, max_length=16)
    nome_volume: str | None = Field(default=None, max_length=255)
    sistema_arquivos: str | None = Field(default=None, max_length=40)
    capacidade_bytes: int | None = Field(default=None, ge=0)
    espaco_livre_bytes: int | None = Field(default=None, ge=0)
    percentual_livre: float | None = Field(default=None, ge=0, le=100)
    falha_leitura: bool = False


class InterfaceSchema(BaseModel):
    model_config = ConfigExtra

    nome: str | None = Field(default=None, max_length=160)
    status: str | None = Field(default=None, max_length=40)
    velocidade_mbps: int | None = Field(default=None, ge=0)


class RedeSchema(BaseModel):
    model_config = ConfigExtra

    ip: str | None = Field(default=None, max_length=64)
    mac: str | None = Field(default=None, max_length=64)
    dns: list[str] = Field(default_factory=list, max_length=16)
    gateway: str | None = Field(default=None, max_length=64)
    dhcp: bool | None = None
    interfaces: list[InterfaceSchema] = Field(default_factory=list, max_length=32)


class ProcessoSchema(BaseModel):
    model_config = ConfigExtra

    nome: str = Field(min_length=1, max_length=255)
    pid: int = Field(ge=0, le=2147483647)
    memoria_bytes: int | None = Field(default=None, ge=0)
    cpu_percent: float | None = Field(default=None, ge=0)


class ServicoSchema(BaseModel):
    model_config = ConfigExtra

    nome: str = Field(min_length=1, max_length=160)
    nome_amigavel: str | None = Field(default=None, max_length=255)
    estado: str = Field(min_length=1, max_length=40)
    tipo_inicializacao: str | None = Field(default=None, max_length=40)
    critico: bool = False


class EventoSchema(BaseModel):
    model_config = ConfigExtra

    log: str = Field(min_length=1, max_length=80)
    origem: str | None = Field(default=None, max_length=160)
    event_id: int = Field(ge=0, le=2147483647)
    nivel: str = Field(default="info", pattern="^(critical|error|warning|info)$")
    mensagem: str | None = Field(default=None, max_length=4000)
    event_record_id: str | None = Field(default=None, max_length=80)
    timestamp: datetime


class TemporarioSchema(BaseModel):
    model_config = ConfigExtra

    caminho: str = Field(min_length=1, max_length=512)
    quantidade_arquivos: int | None = Field(default=None, ge=0)
    bytes: int | None = Field(default=None, ge=0)


class DefenderSchema(BaseModel):
    model_config = ConfigExtra

    antivirus_enabled: bool | None = None
    real_time_enabled: bool | None = None
    assinaturas_atualizadas: bool | None = None
    ultima_atualizacao_assinaturas: datetime | None = None


class AtualizacaoSchema(BaseModel):
    model_config = ConfigExtra

    titulo: str | None = Field(default=None, max_length=255)
    instalada_em: datetime | None = None
    kb: str | None = Field(default=None, max_length=40)


class PayloadEnroll(BaseModel):
    model_config = ConfigExtra

    sistema: SistemaSchema
    agente: AgenteInfoSchema | None = None


class PayloadIngest(BaseModel):
    model_config = ConfigExtra

    schema_version: str = Field(default="1.0", max_length=20)
    coletado_em: datetime
    agente: AgenteInfoSchema | None = None
    sistema: SistemaSchema
    cpu: CpuSchema | None = None
    memoria: MemoriaSchema | None = None
    discos_fisicos: list[DiscoFisicoSchema] = Field(default_factory=list, max_length=32)
    volumes: list[VolumeSchema] = Field(default_factory=list, max_length=32)
    rede: RedeSchema | None = None
    processos: list[ProcessoSchema] = Field(default_factory=list, max_length=20)
    servicos: list[ServicoSchema] = Field(default_factory=list, max_length=200)
    eventos: list[EventoSchema] = Field(default_factory=list, max_length=100)
    temporarios: list[TemporarioSchema] = Field(default_factory=list, max_length=32)
    defender: DefenderSchema | None = None
    atualizacoes: list[AtualizacaoSchema] = Field(default_factory=list, max_length=100)
    dados_adicionais: dict[str, Any] = Field(default_factory=dict)
