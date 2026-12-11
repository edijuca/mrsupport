"""Schemas das requisições administrativas."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field, field_validator

from app.core.security import senha_e_forte


class LoginRequest(BaseModel):
    login: str = Field(min_length=1, max_length=80)
    senha: str = Field(min_length=1, max_length=256)


class UsuarioCreate(BaseModel):
    nome: str = Field(min_length=2, max_length=160)
    login: str = Field(min_length=3, max_length=80, pattern=r"^[a-zA-Z0-9._-]+$")
    email: str | None = Field(default=None, max_length=255)
    senha: str = Field(min_length=12, max_length=256)
    perfil: str = Field(default="tecnico", pattern="^(admin|tecnico|visualizador)$")

    @field_validator("senha")
    @classmethod
    def validar_senha(cls, valor: str) -> str:
        ok, mensagem = senha_e_forte(valor)
        if not ok:
            raise ValueError(mensagem)
        return valor


class UsuarioUpdate(BaseModel):
    nome: str | None = Field(default=None, min_length=2, max_length=160)
    email: str | None = Field(default=None, max_length=255)
    perfil: str | None = Field(default=None, pattern="^(admin|tecnico|visualizador)$")
    ativo: bool | None = None


class ClienteCreate(BaseModel):
    nome: str = Field(min_length=2, max_length=160)
    descricao: str | None = Field(default=None, max_length=2000)


class ClienteUpdate(BaseModel):
    nome: str | None = Field(default=None, min_length=2, max_length=160)
    descricao: str | None = Field(default=None, max_length=2000)
    ativo: bool | None = None


class ComputadorUpdate(BaseModel):
    nome_amigavel: str | None = Field(default=None, max_length=255)
    cliente_id: int | None = None
    localizacao: str | None = Field(default=None, max_length=255)
    observacoes: str | None = Field(default=None, max_length=4000)
    status: str | None = Field(default=None, pattern="^(online|offline|atencao|critico)$")


class AlertaUpdate(BaseModel):
    status: str = Field(pattern="^(aberto|em_analise|resolvido|ignorado)$")
    responsavel: str | None = Field(default=None, max_length=160)


class InstallTokenCreate(BaseModel):
    cliente_id: int | None = None
    descricao: str | None = Field(default=None, max_length=200)
    validade_horas: int = Field(default=168, ge=1, le=8760)


class RegraUpdate(BaseModel):
    ativa: bool | None = None
    severidade: str | None = Field(default=None, pattern="^(info|atencao|critico)$")
    parametros: dict[str, Any] | None = None


class ConfigUpdate(BaseModel):
    valores: dict[str, Any] = Field(min_length=1)
