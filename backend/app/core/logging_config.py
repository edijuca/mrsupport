"""Logging com redação de segredos (tokens, senhas, bearer)."""

from __future__ import annotations

import logging
import re

PADROES = [
    re.compile(r"(ms[ai]_[A-Za-z0-9_\-]{8,})"),
    re.compile(r"(Bearer\s+)[A-Za-z0-9._\-]+", re.IGNORECASE),
    re.compile(r"(\"(?:senha|password|token|access_token)\"\s*:\s*\")[^\"]*(\")", re.IGNORECASE),
    re.compile(r"((?:senha|password|token)\s*[=:]\s*)\S+", re.IGNORECASE),
]


def redigir(texto: str) -> str:
    for padrao in PADROES:
        if padrao.pattern.startswith('("'):
            texto = padrao.sub(r"\1***\2", texto)
        elif "Bearer" in padrao.pattern:
            texto = padrao.sub(r"\1***", texto)
        elif "ms[ai]" in padrao.pattern:
            texto = padrao.sub("***TOKEN_REDIGIDO***", texto)
        else:
            texto = padrao.sub(r"\1***", texto)
    return texto


class FiltroRedacao(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.msg = redigir(str(record.msg))
        if record.args:
            if isinstance(record.args, dict):
                record.args = {k: redigir(str(v)) for k, v in record.args.items()}
            else:
                record.args = tuple(redigir(str(a)) for a in record.args)
        return True


def configurar_logging(nivel: str = "INFO") -> None:
    raiz = logging.getLogger()
    if any(isinstance(f, FiltroRedacao) for f in raiz.filters):
        return
    raiz.addFilter(FiltroRedacao())
    formatador = logging.Formatter(
        "%(asctime)s %(levelname)s %(name)s %(message)s", datefmt="%Y-%m-%dT%H:%M:%S%z"
    )
    for handler in raiz.handlers:
        handler.setFormatter(formatador)
        handler.addFilter(FiltroRedacao())
    logging.getLogger().setLevel(getattr(logging, nivel.upper(), logging.INFO))
