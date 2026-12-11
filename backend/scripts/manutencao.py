#!/usr/bin/env python3
"""Executa a rotina de retenção e imprime o resumo (usada pelo systemd timer)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.database import SessionLocal  # noqa: E402
from app.services.manutencao import executar  # noqa: E402


def main() -> None:
    db = SessionLocal()
    try:
        resultado = executar(db)
        print(json.dumps(resultado, ensure_ascii=False))
    finally:
        db.close()


if __name__ == "__main__":
    main()
