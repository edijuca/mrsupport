"""Primitivas criptográficas: senhas, JWT e tokens de agente.

Nenhuma senha ou token é gravado em texto puro. Tokens são HMAC-SHA256 com pepper
de configuração; senhas usam bcrypt com pré-hash SHA-256 (evita limite de 72 bytes).
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import re
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any

import bcrypt
import jwt

from app.core.config import settings

ALGORITMO = "HS256"
EMISSOR = "mrsupport"


def hash_senha(senha: str) -> str:
    material = base64.b64encode(hashlib.sha256(senha.encode("utf-8")).digest())
    return bcrypt.hashpw(material, bcrypt.gensalt(rounds=12)).decode("ascii")


# Alias em inglês para compatibilidade com os módulos que usam essa nomenclatura.
hash_password = hash_senha


def verificar_senha(senha: str, hash_armazenado: str) -> bool:
    try:
        material = base64.b64encode(hashlib.sha256(senha.encode("utf-8")).digest())
        return bcrypt.checkpw(material, hash_armazenado.encode("ascii"))
    except (ValueError, TypeError):
        return False


def senha_e_forte(senha: str) -> tuple[bool, str]:
    if len(senha) < 12:
        return False, "A senha deve ter no mínimo 12 caracteres."
    if not re.search(r"[a-z]", senha):
        return False, "A senha deve conter letra minúscula."
    if not re.search(r"[A-Z]", senha):
        return False, "A senha deve conter letra maiúscula."
    if not re.search(r"\d", senha):
        return False, "A senha deve conter número."
    if not re.search(r"[^\w\s]", senha):
        return False, "A senha deve conter caractere especial."
    return True, ""


def gerar_token(prefixo: str) -> str:
    return f"{prefixo}_{secrets.token_urlsafe(32)}"


def hash_token(token: str) -> str:
    return hmac.new(
        settings.token_pepper.encode("utf-8"), token.encode("utf-8"), hashlib.sha256
    ).hexdigest()


def prefixo_token(token: str) -> str:
    return token[:12]


def token_valido(token: str, hash_armazenado: str) -> bool:
    return hmac.compare_digest(hash_token(token), hash_armazenado)


def criar_jwt(usuario_id: int, perfil: str, jti: str | None = None) -> tuple[str, str, int]:
    jti = jti or secrets.token_urlsafe(24)
    agora = datetime.now(timezone.utc)
    expira = agora + timedelta(minutes=settings.access_token_expire_minutes)
    payload: dict[str, Any] = {
        "sub": str(usuario_id),
        "perfil": perfil,
        "jti": jti,
        "iat": int(agora.timestamp()),
        "exp": int(expira.timestamp()),
        "iss": EMISSOR,
    }
    return jwt.encode(payload, settings.secret_key, algorithm=ALGORITMO), jti, int(
        (expira - agora).total_seconds()
    )


def decodificar_jwt(token: str) -> dict[str, Any] | None:
    try:
        dados = jwt.decode(
            token,
            settings.secret_key,
            algorithms=[ALGORITMO],
            issuer=EMISSOR,
            options={"require": ["exp", "iat", "sub", "jti"]},
        )
        return dados
    except jwt.PyJWTError:
        return None
