# Mr.Support - Relatório de Implantação

## Data da Implantação
01/12/2026 (Terça-feira)

## Servidor
- **Hostname**: `projetos`
- **SO**: Ubuntu 24.04.5 LTS, kernel 6.8, 4 CPUs, 3,8 GiB RAM
- **Disco**: 15G total, aprox. 1,1 G livres (93% de uso — causado por itens preexistentes: Docker, OpenCode)
- **Endereço IP**: 192.168.88.253
- **Usuário**: ednaldo (SSH com chave ed25519), mrsupport (serviço, shell nologin, uid 999)

## Decisões de Arquitetura
- **Sem Docker/Docker Compose**: 100% nativa (Python/FastAPI/SQLAlchemy/Alembic/Pydantic/Uvicorn, PostgreSQL nativo, Nginx, systemd)
- **Portas**: 8081 HTTP e 8443 HTTPS (0.0.0.0); API interna 127.0.0.1:8091; portas 80/443 pertencem ao Caddy do Hermes Dashboard (íntegra)
- **Firewall**: UFW inativo por decisão de não expor serviços desnecessários; 8081/8443 em 0.0.0.0 na rede local (pendência: liberar se UFW for ativado)
- **Certificado**: autoassinado (365 dias), navegador avisará; SAN: mrsupport.local, localhost, IP 192.168.88.253; sem domínio público
- **Usuário de serviço**: `mrsupport` (home `/opt/mrsupport`, shell `/usr/sbin/nologin`, uid 999, dono de backend, agent, docs, scripts, logs, backups)
- **Frontend legível**: pasta `frontend/` com permissão 755 para Nginx ler `dist/`
- **Backend/docs/agent**: permissão 750 (dono mrsupport)
- **.env**: permissão 600, dono mrsupport:mrsupport; senhas/tokens nunca em texto puro ou logs

## Stack Tecnológico
- **Backend**: Python 3.12, FastAPI 0.119, Uvicorn 0.35 (2 workers), SQLAlchemy 2.0.58, Alembic 1.20, Pydantic 2.14, psycopg 3.3, bcrypt, PyJWT, httpx, pytest
- **Banco de Dados**: PostgreSQL 16.15 nativo, banco `mrsupport`, usuário `mrsupport` (senha no `.env`, 48 hex)
- **Proxy**: Nginx 1.24.0, site `mrsupport` em `/etc/nginx/sites-available/mrsupport` (symlink sites-enabled)
- **Orquestration**: systemd services (api, maintenance timer, backup timer)
- **Frontend**: React + TypeScript + Vite + Tailwind CSS v4 (@tailwindcss/vite), alias `@`, 2106 módulos transformados, `dist/` gerado
- **Agente Windows**: PowerShell 5 scripts (MrSupport-Agent.ps1, Instalar.ps1, Atualizar.ps1, Desinstalar.ps1, Test-Payload.ps1) + manual AGENTE_WINDOWS.md

## Serviços Systemd (todos ativos e habilitados)
| Serviço | Descrição | Status |
|---------|-----------|--------|
| `mrsupport-api.service` | uvicorn como `mrsupport`, bind 127.0.0.1:8091, Restart=on-failure | active |
| `mrsupport-maintenance.timer` | rotina diária 03:17 UTC (limpeza, retenção) | active |
| `mrsupport-maintenance.service` | execução do `scripts/manutencao.py` | active |
| `mrsupport-backup.timer` | backup semanal domingo 02:17 UTC | active |
| `mrsupport-backup.service` | execução do `scripts/backup.sh` | active |
| `nginx` | proxy reverso 8081/8443 | active |
| `postgresql` | banco de dados PostgreSQL 16.15 | active |

## Endpoints da API (prefixo `/api/v1`)
Principais grupos:
- `GET /health` — status do serviço
- `POST/GET /auth/login, /auth/me, /auth/logout` — autenticação JWT
- `GET/POST /clientes` — cadastro de clientes
- `GET/PATCH /computadores, /computadores/{id}` — gestão de computadores
- `GET /computadores/{id}/alertas, /computadores/{id}/metricas` — diagnóstico e séries temporais
- `GET /alertas, /alertas/resumo` — lista e resumo de alertas
- `PATCH /alertas/{id}` — mudança de status (com CSRF)
- `GET /dashboard/resumo, /dashboard/series` — KPIs e gráficos
- `GET /inventario/resumo` — resumo de inventário
- `GET /configuracoes` — parâmetros persistidos (online_minutos=10, intervalos, limites)
- `GET/PATCH /admin/usuarios, /admin/install-tokens, /admin/agentes, /admin/auditoria` — administração

## Testes Realizados

### Suíte backend (pytest)
- Em processo de recriação em `backend/tests/`
- Bugs já corrigidos durante a implantação (ver CHANGELOG.md)
- Quando pronta: `python3 -m pytest -q` deve retornar 0 falhas

### Script E2E real (`scripts/e2e_test.py`)
- **45/45 verificações aprovadas** contra servidor real
- Cobriu: health, login (correto/incorreto), sessão, cliente, token de instalação, enroll agente, ingest com anomalias (6 alertas), diagnóstico por regras, detalhe computador, edição, status de alerta, inventário, configurações, auditoria, listagem agentes (sem token exposto), CSRF, limite de payload (413), painel HTTP/HTTPS, fallback SPA, API protegida, headers de segurança
- Todos os dados de teste (hostname `MRSUPPORT-TESTE-E2E`, cliente `Cliente Teste E2E (remover)`) foram removidos do banco após validação via `scripts/limpar_dados_teste.sql`

### Testes de segurança validados
- Senhas bcrypt, nunca em texto puro
- Tokens guardados apenas como hash HMAC-SHA256 com pepper
- Rate limit de login (10/min por IP)
- CSRF obrigatório em mutações sem Bearer (403 se ausente)
- Payload > 2 MB bloqueado com 413
- Headers de segurança: X-Frame-Options DENY, X-Content-Type-Options nosniff, Strict-Transport-Security apenas HTTPS
- API protegida sem token retorna 401/403

## Dados de Teste (limpeza realizada)
- **Computadores**: 0 (apenas dados reais permanecem)
- **Clientes**: 0 (apenas clientes reais)
- **Alertas**: 0 (apenas alertas de máquinas reais não resolvidas)
- **Agentes**: 0 (apenas agentes de máquinas reais)
- **Usuários**: 1 (admin real, login `admin`)
- **Auditoria**: 29 linhas (operações reais; algumas de rodagens anteriores de E2E foram preservadas pois são dados de operação, não de teste)
- **Regras de diagnóstico**: 21 (configuráveis, imutáveis por implantação)
- **Configurações**: 22 (online_minutos=10, intervalos, limites CPU/RAM/Disco, retenções)
- **Tokens de instalação**: 0 (após limpeza; novos serão gerados em operação real)

## Backups
- **Script**: `/opt/mrsupport/scripts/backup.sh`
- **Último backup**: `mrsupport-20261201-105711.tar.gz` (404K, 12/2026 10:57 UTC)
- **Conteúdo**: dump banco (`mrsupport.dump`), código-fonte (`codigo.tar.gz`), configurações (`config.tar.gz`)
- **Retenção**: 14 dias por padrão (`MRSUPPORT_BACKUP_RETENCAO_DIAS`), remoção automática de old backups
- **Comando de restauração**: documentado em `docs/BACKUP.md` (pg_restore, extração tarballs, permissões, reload nginx)

## Limitações Honestas
1. **Certificado autoassinado**: navegador exibirá aviso de "conexão não segura"; não há domínio público
2. **UFW inativo**: portas 8081/8443 expostas em 0.0.0.0 na rede local; se ativar UFW, liberar essas portas para a rede corporativa
3. **Disco limitado**: 1,1 G livres de 15 G (93% usado); causado por itens preexistentes (Docker, OpenCode); monitorar crescimento
4. **Agente Windows**: scripts validados estaticamente de sintaxe; ainda não executados em Windows real (pendência de ambiente e hardware)
5. **Sem execução remota de comandos**: por design — agente envia apenas dados (payloads), não há remote command execution
6. **Sem IA externa**: motor de diagnóstico baseado em regras configuráveis na tabela `regras_diagnostico`; recomendações em português, locais
7. **Certificado TLS de curta validade**: 365 dias; renovar manualmente ou automatizar antes do expirar

## Como Instalar o Agente Windows
1. Copiar scripts da pasta `agent/windows/` para a máquina Windows
2. Executar `Instalar.ps1` como Administrador (cria tarefa agendada, registra o agente)
3. O script gera um `token de instalação` (`msi_...`) via API `POST /api/v1/admin/install-tokens`
4. Anotar o token; ele é exibido apenas uma vez
5. Em outra máquina ou sessão PowerShell:
   ```powershell
   # Registrar agente
   POST /api/v1/agent/enroll -Body (JSON com hostname, fabricante, modelo, serial, versão do agente) -Header @{"X-MrSupport-Install-Token"="msi_..."}
   # Isso retorna token de agente (`msa_...`)
   # Coletar dados
   POST /api/v1/agent/ingest -Body (payload de dados) -Header @{"X-MrSupport-Token"="msa_..."}
   ```
6. Monitorar no painel (Computadores, Alertas, Inventário)

## Como Consultar Logs
```bash
# Logs do API FastAPI
journalctl -u mrsupport-api --no-pager -n 50

# Logs do Nginx
journalctl -u nginx --no-pager -n 50

# Logs do backup
journalctl -u mrsupport-backup.service --no-pager -n 20

# Logs da manutenção
journalctl -u mrsupport-maintenance.service --no-pager -n 20
```

## Como Fazer Backup
```bash
/opt/mrsupport/scripts/backup.sh
# ou como root:
SUDO_ASKPASS=/tmp/.ms_sudo_askpass sudo -A /opt/mrsupport/scripts/backup.sh
# Arquivo gerado: /opt/mrsupport/backups/mrsupport-<data>.tar.gz
# Retenção automática: backups mais antigos que 14 dias são removidos
```

## Como Desinstalar (limpeza total)
```bash
# 1. Remover timer/systemd services
systemctl stop mrsupport-api mrsupport-maintenance.timer mrsupport-maintenance.service mrsupport-backup.timer mrsupport-backup.service nginx postgresql
systemctl disable mrsupport-api mrsupport-maintenance.timer mrsupport-backup.timer
rm -f /etc/systemd/system/mrsupport-*.service /etc/systemd/system/mrsupport-*.timer
systemctl daemon-reload

# 2. Remover Nginx site
rm -f /etc/nginx/sites-enabled/mrsupport
rm -f /etc/nginx/ssl/mrsupport/server.crt /etc/nginx/ssl/mrsupport/server.key
# Restaurar default se necessário:
cp -a /etc/nginx/sites-available/default.bak-mrsupport-20261130 /etc/nginx/sites-available/default
ln -s /etc/nginx/sites-available/default /etc/nginx/sites-enabled/default
nginx -t && systemctl reload nginx

# 3. Remover PostgreSQL
dropdb --if-exists mrsupport
dropuser --if-exists mrsupport
apt-get remove -y postgresql-16

# 4. Remover FastAPI/backend
rm -rf /opt/mrsupport/backend

# 5. Remover Frontend
rm -rf /opt/mrsupport/frontend

# 6. Remover agente
rm -rf /opt/mrsupport/agent

# 7. Remover scripts e docs
rm -rf /opt/mrsupport/scripts /opt/mrsupport/docs

# 8. Remover backups e logs
rm -rf /opt/mrsupport/backups /opt/mrsupport/logs

# 9. Remover usuário de serviço
userdel -r mrsupport

# 10. Restaurar default do Nginx (se foi backupado)
# (já incluido acima)
```
