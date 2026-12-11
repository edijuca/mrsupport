#!/usr/bin/env python3
"""Cadastra o administrador inicial (ou novos administradores) com segurança.

Uso interativo:
    python3 scripts/criar_admin.py

Uso automatizado (sem senha na linha de comando):
    MRSUPPORT_ADMIN_NOME="..." MRSUPPORT_ADMIN_LOGIN="..." \
    MRSUPPORT_ADMIN_EMAIL="..." MRSUPPORT_ADMIN_SENHA="..." \
    python3 scripts/criar_admin.py --nao-interativo
"""

from __future__ import annotations

import argparse
import getpass
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy.orm import Session  # noqa: E402

from app.core.database import SessionLocal  # noqa: E402
from app.core.security import hash_password, senha_e_forte  # noqa: E402
from app.models.models import Sessao, Usuario  # noqa: E402


def ler_valores(nao_interativo: bool) -> tuple[str, str, str | None, str]:
    if nao_interativo:
        nome = os.environ.get("MRSUPPORT_ADMIN_NOME", "")
        login = os.environ.get("MRSUPPORT_ADMIN_LOGIN", "")
        email = os.environ.get("MRSUPPORT_ADMIN_EMAIL") or None
        senha = os.environ.get("MRSUPPORT_ADMIN_SENHA", "")
    else:
        nome = input("Nome completo: ").strip()
        login = input("Login: ").strip()
        email = input("E-mail (opcional): ").strip() or None
        senha = getpass.getpass("Senha (mín. 12 caracteres, maiúscula, minúscula, número e especial): ")
        confirmacao = getpass.getpass("Confirme a senha: ")
        if senha != confirmacao:
            print("ERRO: as senhas não coincidem.", file=sys.stderr)
            raise SystemExit(1)
    return nome, login, email, senha


def redefinir_senha(login: str, nao_interativo: bool) -> None:
    """Define uma nova senha para um usuário já cadastrado, sem exibir o valor."""
    if nao_interativo:
        senha = os.environ.get("MRSUPPORT_ADMIN_SENHA", "")
    else:
        senha = getpass.getpass("Nova senha (mín. 12 caracteres, maiúscula, minúscula, número e especial): ")
        confirmacao = getpass.getpass("Confirme a nova senha: ")
        if senha != confirmacao:
            print("ERRO: as senhas não coincidem.", file=sys.stderr)
            raise SystemExit(1)
    ok, mensagem = senha_e_forte(senha)
    if not ok:
        print(f"ERRO: {mensagem}", file=sys.stderr)
        raise SystemExit(1)

    db: Session = SessionLocal()
    try:
        usuario = db.query(Usuario).filter(Usuario.login == login).first()
        if usuario is None:
            print(f"ERRO: login '{login}' não encontrado. Nenhuma alteração foi feita.", file=sys.stderr)
            raise SystemExit(2)
        usuario.senha_hash = hash_password(senha)
        # Encerra todas as sessões ativas para forçar novo login.
        for sessao in db.query(Sessao).filter(Sessao.usuario_id == usuario.id, Sessao.revogado_em.is_(None)):
            sessao.revogado_em = datetime.now(timezone.utc)
        db.commit()
        print(f"Senha redefinida para o login '{login}' e sessões ativas revogadas.")
        print("A senha não foi exibida nem gravada em log.")
    finally:
        db.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Criar administrador do Mr.Support")
    parser.add_argument("--nao-interativo", action="store_true")
    parser.add_argument(
        "--redefinir-login",
        metavar="LOGIN",
        help="Redefine a senha de um administrador existente (não cria novo usuário).",
    )
    args = parser.parse_args()

    if args.redefinir_login:
        redefinir_senha(args.redefinir_login, args.nao_interativo)
        return

    nome, login, email, senha = ler_valores(args.nao_interativo)
    if len(nome) < 2 or len(login) < 3:
        print("ERRO: nome e login devem ser preenchidos.", file=sys.stderr)
        raise SystemExit(1)
    ok, mensagem = senha_e_forte(senha)
    if not ok:
        print(f"ERRO: {mensagem}", file=sys.stderr)
        raise SystemExit(1)

    db: Session = SessionLocal()
    try:
        duplicado = (
            db.query(Usuario)
            .filter((Usuario.login == login) | (Usuario.email == email if email else False))
            .first()
        )
        if duplicado:
            print("ERRO: login ou e-mail já cadastrado. Nenhuma alteração foi feita.", file=sys.stderr)
            raise SystemExit(2)
        usuario = Usuario(
            nome=nome,
            login=login,
            email=email,
            senha_hash=hash_password(senha),
            perfil="admin",
            ativo=True,
        )
        db.add(usuario)
        db.commit()
        print(f"Administrador criado com sucesso: id={usuario.id} login={usuario.login}")
        print("A senha não foi exibida nem gravada em log.")
    finally:
        db.close()


if __name__ == "__main__":
    main()
