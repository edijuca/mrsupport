#!/usr/bin/env bash
# Mr.Support - backup do banco, configurações e código implantado.
#
# Executado pelo systemd (mrsupport-backup.service) como root ou manualmente:
#   /opt/mrsupport/scripts/backup.sh
#
# O que é salvo:
#   * dump do banco PostgreSQL (mrsupport), formato custom do pg_dump
#   * código-fonte do backend (app, migrations, scripts, requirements)
#   * frontend compilado (dist)
#   * agente Windows
#   * documentação
#   * configurações: .env, unidades systemd, config do Nginx, certificado TLS
# O que NÃO é salvo: .venv, caches, __pycache__, node_modules.
#
# Restauração: documentada em /opt/mrsupport/docs/BACKUP.md
set -euo pipefail

RETENCAO_DIAS="${MRSUPPORT_BACKUP_RETENCAO_DIAS:-14}"
BASE="/opt/mrsupport"
DESTINO="${MRSUPPORT_BACKUP_DIR:-/opt/mrsupport/backups}"
TIMESTAMP="$(date +%Y%m%d-%H%M%S)"
TMP="$(mktemp -d /opt/mrsupport/backups/.tmp.XXXXXX)"
ARQUIVO="${DESTINO}/mrsupport-${TIMESTAMP}.tar.gz"

trap 'rm -rf "$TMP"' EXIT
mkdir -p "$DESTINO"
chmod 750 "$DESTINO"

echo "[backup] ${TIMESTAMP} iniciando"

# 1. Banco PostgreSQL (sem senha: autenticação local via peer do usuário postgres)
runuser -u postgres -- pg_dump -Fc mrsupport > "${TMP}/mrsupport.dump"
echo "[backup] dump do banco: $(du -h "${TMP}/mrsupport.dump" | cut -f1)"

# 2. Código e frontend
tar czf "${TMP}/codigo.tar.gz" \
    -C "$BASE" \
    --exclude='backend/.venv' \
    --exclude='__pycache__' \
    --exclude='*.pyc' \
    --exclude='*.map' \
    --exclude='frontend/node_modules' \
    backend/app backend/migrations backend/scripts backend/requirements.txt \
    backend/alembic.ini frontend agent docs scripts

# 3. Configurações e segredos (permissão restrita)
mkdir -p "${TMP}/config"
cp -a "${BASE}/backend/.env" "${TMP}/config/env" 2>/dev/null || true
mkdir -p "${TMP}/config/tls"
cp -a /etc/nginx/sites-available/mrsupport "${TMP}/config/nginx-mrsupport.conf"
[ -f /etc/nginx/sites-available/default.bak-mrsupport-20261130 ] && \
    cp -a /etc/nginx/sites-available/default.bak-mrsupport-20261130 "${TMP}/config/nginx-default.bak" || true
cp -a /etc/nginx/conf.d/mrsupport-hsts.conf "${TMP}/config/nginx-hsts.conf" 2>/dev/null || true
cp -a /etc/systemd/system/mrsupport-api.service "${TMP}/config/" 2>/dev/null || true
cp -a /etc/systemd/system/mrsupport-maintenance.service "${TMP}/config/" 2>/dev/null || true
cp -a /etc/systemd/system/mrsupport-maintenance.timer "${TMP}/config/" 2>/dev/null || true
cp -a /etc/systemd/system/mrsupport-backup.service "${TMP}/config/" 2>/dev/null || true
cp -a /etc/systemd/system/mrsupport-backup.timer "${TMP}/config/" 2>/dev/null || true
cp -a /etc/nginx/ssl/mrsupport/server.crt /etc/nginx/ssl/mrsupport/server.key "${TMP}/config/tls/" 2>/dev/null || true
chmod 600 "${TMP}/config/env" "${TMP}/config/tls/server.key" 2>/dev/null || true

tar czf "${TMP}/config.tar.gz" -C "$TMP" config
rm -rf "${TMP}/config"

# Conteúdo final do backup: mrsupport.dump (pg_dump), codigo.tar.gz e config.tar.gz
tar czf "$ARQUIVO" -C "$TMP" .
chmod 600 "$ARQUIVO"
echo "[backup] arquivo gerado: ${ARQUIVO} ($(du -h "$ARQUIVO" | cut -f1))"

# 4. Retenção
REMOVIDOS=0
while IFS= read -r antigo; do
    rm -f "$antigo"
    REMOVIDOS=$((REMOVIDOS + 1))
done < <(find "$DESTINO" -maxdepth 1 -name 'mrsupport-*.tar.gz' -mtime +"$RETENCAO_DIAS" -print)

TOTAL=$(find "$DESTINO" -maxdepth 1 -name 'mrsupport-*.tar.gz' | wc -l)
echo "[backup] retenção de ${RETENCAO_DIAS} dias: ${REMOVIDOS} arquivo(s) removido(s), ${TOTAL} mantido(s)"

# 5. Registra o resultado na tabela de manutenção (se o banco estiver disponível)
if [ -x "${BASE}/backend/.venv/bin/python" ] && [ -f "${BASE}/backend/.env" ]; then
    ( cd "${BASE}/backend" && MRSUPPORT_BACKUP_ARQUIVO="$ARQUIVO" .venv/bin/python - <<'PY' || echo "[backup] aviso: não foi possível registrar no banco"
import os
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.getcwd())
try:
    from app.core.database import SessionLocal
    from app.models.models import ManutencaoLog
except Exception as exc:
    print(f"[backup] aviso: registro de manutenção indisponível ({type(exc).__name__})")
    raise SystemExit(0)

sessao = SessionLocal()
try:
    agora = datetime.now(timezone.utc)
    sessao.add(
        ManutencaoLog(
            iniciado_em=agora,
            finalizado_em=datetime.now(timezone.utc),
            status="concluido",
            detalhes={"tipo": "backup", "arquivo": os.environ["MRSUPPORT_BACKUP_ARQUIVO"]},
        )
    )
    sessao.commit()
finally:
    sessao.close()
PY
    ) || true
fi

echo "[backup] concluído"
