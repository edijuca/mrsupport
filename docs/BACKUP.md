# Mr.Support - Backup e Restauração

## Política de Backup

### Frequência
- **Semanal**: domingos às 02:17 UTC (timer `mrsupport-backup.timer`)
- **Personalizável**: variável `MRSUPPORT_BACKUP_RETENCAO_DIAS` (padrão 14 dias)

### O que é salvo
Cada backup (`/opt/mrsupport/backups/mrsupport-<data>.tar.gz`) contém:

1. **Dump do banco PostgreSQL** (`mrsupport.dump`)
   - `pg_dump -Fc mrsupport` (formato custom)
   - Banco: `mrsupport`, usuário `mrsupport`
   - Inclui todas as 16 tabelas, 21 regras, 22 configurações, dados de configuração
   - **Não inclui** dados de teste (MRSUPPORT-TESTE-E2E, etc.) — esses são removidos manualmente antes ou após validação

2. **Código-fonte e configurações** (`codigo.tar.gz`)
   - `backend/app/`, `backend/migrations/`, `backend/scripts/`, `backend/requirements.txt`, `alembic.ini`
   - `frontend/` (src e dist compilado)
   - `agent/windows/` (scripts PowerShell)
   - `docs/` (documentação completa)
   - `scripts/` (backup.sh, limpar_dados_teste.sql, etc.)
   - **Excluído**: `.venv`, `__pycache__`, `node_modules`, `*.map`, `backups/`, `logs/`

3. **Configurações e segredos** (`config.tar.gz`)
   - `/opt/mrsupport/backend/.env` (perm 600, dono mrsupport:mrsupport)
   - `/etc/nginx/sites-available/mrsupport` (config 8081/8443)
   - `/etc/nginx/sites-available/default.bak-mrsupport-20261130` (backup do default original)
   - `/etc/nginx/conf.d/mrsupport-hsts.conf`
   - `/etc/systemd/system/mrsupport-api.service`
   - `/etc/systemd/system/mrsupport-maintenance.service`
   - `/etc/systemd/system/mrsupport-maintenance.timer`
   - `/etc/systemd/system/mrsupport-backup.service`
   - `/etc/systemd/system/mrsupport-backup.timer`
   - `/etc/nginx/ssl/mrsupport/server.crt` e `server.key` (key perm 600)

### O que NÃO é salvo
- `.venv`, caches Python, `__pycache__`, arquivos `.pyc`
- `frontend/node_modules`, `package-lock.json`
- Pasta `backups/` (os arquivos de backup anteriores)
- Pasta `logs/` (logs ativos, rotacionados separadamente)
- Dados de teste identificados (hostname `MRSUPPORT-TESTE-E2E`, cliente `Cliente Teste E2E (remover)`, etc.)

## Execução do Backup

### Manual
```bash
/opt/mrsupport/scripts/backup.sh
# ou como root:
SUDO_ASKPASS=/tmp/.ms_sudo_askpass sudo -A /opt/mrsupport/scripts/backup.sh
```

### Automático
- Timer systemd: `mrsupport-backup.timer` (domingo 02:17 UTC)
- Serviço: `mrsupport-backup.service` (oneshot, executa o script)
- Logs: `/opt/mrsupport/logs/backup.log` e `journalctl -u mrsupport-backup.service`

### Exemplo de saída esperada
```
[backup] 20261201-105711 iniciando
[backup] dump do banco: 108K
[backup] arquivo gerado: /opt/mrsupport/backups/mrsupport-20261201-105711.tar.gz (404K)
[backup] retenção de 14 dias: 0 arquivo(s) removido(s), 1 mantido(s)
[backup] concluído
```

## Restauração

### Pré-requisitos
- Arquivo de backup: `/opt/mrsupport/backups/mrsupport-<data>.tar.gz`
- Acesso root ao servidor
- PostgreSQL em execução
- Nginx parado durante restauração (opcional, mas recomendado)

### Passo a Passo

#### 1. Preparar ambiente
```bash
# Criar diretório temporário
mkdir -p /tmp/mrsupport-restore
cd /tmp/mrsupport-restore

# Extrair backup
SUDO_ASKPASS=/tmp/.ms_sudo_askpass sudo -A tar xzf /opt/mrsupport/backups/mrsupport-20261201-105711.tar.gz
```

#### 2. Restaurar banco de dados
```bash
# Como usuário postgres
SUDO_ASKPASS=/tmp/.ms_sudo_askpass sudo -u postgres pg_restore -d mrsupport \
  --no-owner --no-acl /opt/mrsupport-restore/mrsupport.dump

# Verificar contagens
SUDO_ASKPASS=/tmp/.ms_sudo_askpass sudo -u postgres psql -d mrsupport -c "
  SELECT table_name, count(*) FROM information_schema.tables 
  WHERE table_schema='public' GROUP BY table_name ORDER BY table_name;
"
```

#### 3. Restaurar código e configurações
```bash
# Copiar código-fonte (excluindo .venv, caches, node_modules)
rsync -av --exclude='.venv' --exclude='__pycache__' \
  /tmp/mrsupport-restore/codigo.tar.gz/ /opt/mrsupport/
# ou extrair se já estiver na estrutura correta

# Ajustar permissões
chown -R mrsupport:mrsupport /opt/mrsupport
chmod 600 /opt/mrsupport/backend/.env
chmod 750 /opt/mrsupport/backups /opt/mrsupport/logs
chmod 755 /opt/mrsupport/frontend
```

#### 4. Restaurar certificados e Nginx
```bash
cp -a /tmp/mrsupport-restore/config/tls/server.crt /etc/nginx/ssl/mrsupport/server.crt
cp -a /tmp/mrsupport-restore/config/tls/server.key /etc/nginx/ssl/mrsupport/server.key
chmod 600 /etc/nginx/ssl/mrsupport/server.key
nginx -t && systemctl reload nginx
```

#### 5. Restaurar systemd services
```bash
cp -a /tmp/mrsupport-restore/config/mrsupport-api.service /etc/systemd/system/
cp -a /tmp/mrsupport-restore/config/mrsupport-maintenance.service /etc/systemd/system/
cp -a /tmp/mrsupport-restore/config/mrsupport-maintenance.timer /etc/systemd/system/
cp -a /tmp/mrsupport-restore/config/mrsupport-backup.service /etc/systemd/system/
cp -a /tmp/mrsupport-restore/config/mrsupport-backup.timer /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now mrsupport-api mrsupport-backup.timer mrsupport-maintenance.timer
```

#### 6. Verificar pós-restauração
```bash
# Health check
curl -fsS http://192.168.88.253:8081/health
curl -ksI https://192.168.88.253:8443/health

# Services
systemctl is-active mrsupport-api nginx postgresql

# Verificar se dados de teste foram removidos (se o backup foi feito pós-limpeza)
SUDO_ASKPASS=/tmp/.ms_sudo_askpass sudo -u postgres psql -d mrsupport -c "
  SELECT 'computadores' AS tabela, count(*) FROM computadores
  UNION ALL SELECT 'clientes', count(*) FROM clientes;
"
```

### Pontos de atenção
1. **Sempre limpar dados de teste antes de fazer backup** (rodar `scripts/limpar_dados_teste.sql`)
2. **Verificar integridade do arquivo** (`tar tzf` lista todos os arquivos esperados)
3. **Permissões do .env**: devem permanecer 600, dono mrsupport:mrsupport
4. **Certificados**: key deve permanecer 600, dono root:root (ou mrsupport:mrsupport se preferir)
5. **Retenção**: old backups são removidos automaticamente após $RETENCAO_DIAS dias via limpeza do script
6. **Nunca restaurar sobre um banco com dados de teste sem limpá-los primeiro**

## Limpeza de Old Backups
O script `backup.sh` remove automaticamente arquivos `mrsupport-*.tar.gz` mais antigos que `MRSUPPORT_BACKUP_RETENCAO_DIAS` (padrão 14 dias) da pasta `/opt/mrsupport/backups/`.

```bash
# Comando manual de limpeza
find /opt/mrsupport/backups/ -maxdepth 1 -name 'mrsupport-*.tar.gz' -mtime +14 -delete
```

### Último backup
```
$ ls -la /opt/mrsupport/backups/
total 412
-rw------- 1 root root 410354 dez  1 10:57 mrsupport-20261201-105711.tar.gz
```
