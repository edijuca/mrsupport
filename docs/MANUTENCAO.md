# Mr.Support - Manutenção

## Rotinas Diárias

### Manutenção de Banco de Dados (timer 03:17 UTC)
- Executado por: `mrsupport-maintenance.timer` + `mrsupport-maintenance.service`
- Script: `/opt/mrsupport/scripts/manutencao.py`
- Frequência: diário, às 03:17 UTC (ajustar fuso conforme necessidade)
- Operações:
  - Limpeza de coletas antigas (> `retencao_coletas_dias` = 90 dias)
  - Limpeza de processos antigos (> `retencao_processos_dias` = 7 dias)
  - Limpeza de eventos antigos (> `retencao_eventos_dias` = 90 dias)
  - Limpeza de sessões expiradas (> `retencao_sessoes_dias` configurável)
  - Limpeza de tokens de instalação expirados
  - Registro de execução na tabela `manutencao_log`
- **Regra crítica**: NUNCA remover alertas não resolvidos (política de segurança)
- Logs: `journalctl -u mrsupport-maintenance --no-pager -f`

### Backup (timer domingo 02:17 UTC)
- Executado por: `mrsupport-backup.timer` + `mrsupport-backup.service`
- Script: `/opt/mrsupport/scripts/backup.sh`
- Frequência: domingo às 02:17 UTC
- O que é salvo:
  - `pg_dump` do banco `mrsupport` (formato custom, arquivo `.dump`)
  - Código-fonte: `backend/app`, `backend/migrations`, `backend/scripts`, `backend/requirements.txt`, `alembic.ini`, `frontend`, `agent`, `docs`
  - Configurações: `.env`, unidades systemd, config do Nginx, certificado TLS
  - **Não inclui**: `.venv`, caches, `__pycache__`, `node_modules`, `backups/`, `logs/`
- Arquivo gerado: `/opt/mrsupport/backups/mrsupport-<data>.tar.gz` (perm 600)
- Retenção: configurável por `MRSUPPORT_BACKUP_RETENCAO_DIAS` (padrão 14 dias)
- Logs: `/opt/mrsupport/logs/backup.log` e journald

## Rotinas Semanais/Eventuais

### Verificar espaço em disco
```bash
df -h /opt/mrsupport
# Alertar quando < 500 MB livres (atualmente ~1,1 G com 93% de uso)
```

### Atualizar pacotes do sistema
```bash
apt-get update && apt-get upgrade -y
# Reiniciar serviços se necessário
systemctl restart mrsupport-api nginx postgresql
```

### Rotacionar logs do journald
```bash
# O sistema gerencia automaticamente, mas pode consultar:
journalctl --disk-usage
journalctl --vacuum-time=7d  # manter 7 dias
```

## Atualização do Sistema

### Atualizar backend (código)
```bash
cd /opt/mrsupport/backend
# Pull se usar git (ou copiar arquivos manualmente)
.venv/bin/pip install -q --no-cache-dir -r requirements.txt
# Verificar migrations se houver mudança de schema
.venv/bin/python -m alembic heads
.venv/bin/python -m alembic upgrade head
systemctl restart mrsupport-api
```

### Atualizar frontend
```bash
cd /opt/mrsupport/frontend
npm install --legacy-peer-deps
npm run build  # gera dist/ novo
# Verificar integridade do dist/ (checksum comparado com baseline)
```

### Renovação de certificado TLS
```bash
# Cert autoassinado: repetir comando openssl a cada 365 dias
openssl req -x509 -newkey rsa:2048 -keyout /etc/nginx/ssl/mrsupport/server.key \
  -out /etc/nginx/ssl/mrsupport/server.crt -days 365 -nodes \
  -subj "/CN=mrsupport.local" -addext "subjectAltName=DNS:mrsupport.local,IP:192.168.88.253"
chmod 600 /etc/nginx/ssl/mrsupport/server.key
nginx -t && systemctl reload nginx
```

## Restrições Importantes
1. **Nunca** reiniciar o PostgreSQL enquanto há coletas em andamento (verificar `manutencao_log` status)
2. **Não** alterar permissões do `.env` abaixo de 600 (expor senha)
3. **Não** remover/sobrescrever serviços Hermes (hermes-dashboard-caddy-1, hermes-dashboard-dashboard-1, hbbs, hbbr)
4. **Não** mexer nas portas 80/443 (pertencem ao Caddy)
5. **Não** desabilitar UFW sem documentar a liberação de 8081/8443

## Verificação Pós-Manutenção
```bash
# 1. Services ativos
systemctl is-active mrsupport-api mrsupport-maintenance.timer mrsupport-backup.timer nginx postgresql

# 2. Health check
curl -fsS http://127.0.0.1:8091/health
curl -fsS http://192.168.88.253:8081/health
curl -ksI https://192.168.88.253:8443/health

# 3. Espaço em disco
df -h /

# 4. Logs sem segredos
journalctl -u mrsupport-api --no-pager -n 10 | grep -iE "erro|fail|exception" || echo "Nenhum erro recente"
```
