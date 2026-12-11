# Mr.Support - Troubleshooting

## Problemas Comuns e Soluções

### 1. Nginx não inicia ou dá erro de porta
#### Sintomas
- `systemctl status nginx` mostra `failed`
- `nginx -t` erro sobre "address already in use" na porta 80 ou 443

#### Causas e Soluções
- **Porta 80 ocupada pelo Caddy do Hermes Dashboard**: Não tocar. O site default do Nginx foi desabilitado (backup em `/etc/nginx/sites-available/default.bak-mrsupport-20261130`).
- **Solução**: Garantir que symlink `/etc/nginx/sites-enabled/mrsupport` exista e `default` esteja removido ou backupado.
  ```bash
  ls -la /etc/nginx/sites-enabled/
  # Deve conter apenas mrsupport, NÃO default
  rm -f /etc/nginx/sites-enabled/default
  nginx -t && systemctl reload nginx
  ```

### 2. Certificado autoassinado causa aviso no navegador
#### Sintomas
- Navegador mostra "Sua conexão não é privada" ou "Risco de segurança"
- O certificado é autoassinado, válido 365 dias, SAN: mrsupport.local, localhost, 192.168.88.253

#### Causas e Soluções
- **Normal expected behavior**: Este é um certificado autoassinado para uso interno.
- **Soluções**:
  - Aceitar o risco no navegador (avançado)
  - Adicionar `mrsupport.local` ao `/etc/hosts` pointing to `192.168.88.253`
  - Para produção: solicitar certificado de CA pública ou usar Let's Encrypt (carece de domínio público)
  - Usar o certificado em trusts do sistema (não recomendado para autoassinado)

### 3. Erro "no such table: configuracoes" em testes
#### Sintomas
- Pytest falha com `no such table: configuracoes` quando usa SQLite em memória

#### Causas e Soluções
- **Correção aplicada**: O fixture `client` nos testes agora substitui `app.core.database.SessionLocal` pelo sessionmaker da engine de teste (conftest.py).
- **Never again**: Certificar-se de que o lifespan dos testes não interfere com o banco real.
- Se surgir novamente: verificar se `Base.metadata.create_all` foi chamado na engine de teste antes de qualquer operação.

### 4. Erro "can't compare offset-naive and offset-aware datetimes"
#### Sintomas
- Exceção `TypeError: can't compare offset-naive and offset-aware datetimes`

#### Causas e Soluções
- **Correção aplicada**: Novo `app/core/datas.py` com função `utc()` padronizada, usada em `deps.py`, `agent.py`, `admin.py`.
- **Prevenção**: Todas as datetime agora são geradas via `from app.core.datas import utc; utc.now()` em vez de `datetime.now()` puro.
- Se surgir: verificar se todas as comparações de datetime usam `utcnow()` ou `utc.now()`.

### 5. CSRF 403 em formulários sem Bearer token
#### Sintomas
- POST/PATCH/DELETE sem `Authorization: Bearer <token>` retorna 403
- A mensagem diz que CSRF é necessário

#### Causas e Soluções
- **Expected behavior**: Mutações feitas sem Bearer token **exigem** header `X-MrSupport-CSRF: 1`.
- **Como resolver**:
  - Incluir `X-MrSupport-CSRF: 1` no header da requisição
  - Ou fazer o login primeiro para definir cookie de sessão, que isenta o CSRF para requisições subsequentes com o mesmo navegador
- **Não é bug**: É proteção intencional. GETs e requisições com Bearer Authorization são isentos.

### 6. Payload acima do limite (413)
#### Sintomas
- POST com corpo > 2 MB retorna 413 Request Entity Too Large

#### Causas e Soluções
- **Dupla proteção**: Middleware `ProtecaoMiddleware` + Nginx `client_max_body_size 2m`
- **Solução**: Reduzir o tamanho do payload ou aumentar `client_max_body_size` no Nginx (não recomendado — 2 MB é o limite de projeto)
- Verificar: `journalctl -u mrsupport-api` para detalhes do erro de payload

### 7. Token de instalação não funciona para ingest
#### Sintomas
- Ao usar token `msi_...` (gerado em `/api/v1/admin/install-tokens`) em `/api/v1/agent/ingest`, retorna 401

#### Causas e Soluções
- **Expected behavior**: Token de instalação (`msi_...`) serve apenas para **enroll** (registrar agente).
- **Ingest** requer token de agente (`msa_...`), gerado via `/api/v1/agent/enroll` usando o token de instalação.
- **Fluxo correto**:
  1. `POST /api/v1/admin/install-tokens` → retorna `msi_...`
  2. `POST /api/v1/agent/enroll` com `msi_...` → retorna `msa_...`
  3. `POST /api/v1/agent/ingest` com `msa_...` → grava dados e gera alertas

### 8. Token revogado ainda funciona (ou não funciona)
#### Sintomas
- Token de agente revogado ainda consegue fazer enroll/ingest
- Ou token revocado bloqueia indevidamente

#### Causas e Soluções
- **Mecanismo**: O JTI (JWT ID) é armazenado como hash HMAC-SHA256 na tabela `sessoes`. Quando revogado, `revogado_em` é preenchido.
- **Comportamento**: Após revogação, o endpoint `/api/v1/auth/me` retorna 401, e quaisquer operações com esse token falham com 401.
- Se token revocado ainda funciona: verificar se o middleware de sessão está sendo executado corretamente e se o hash está sendo comparado corretamente.
- Se token revocado bloqueia indevidamente: verificar se há outras sessões ativas do mesmo usuário que ainda não foram revogadas.

### 9. Dados de teste aparecendo no painel
#### Sintomas
- After E2E test, hostname `MRSUPPORT-TESTE-E2E` aparece em computadores/alertas

#### Causas e Soluções
- **Dados de teste são reais** enquanto o test roda; devem ser removidos após validação.
- **Comando de limpeza**:
  ```bash
  sudo -u postgres psql -d mrsupport -f /opt/mrsupport/scripts/limpar_dados_teste.sql
  ```
- **Antes de backup**: sempre executar limpeza de dados de teste (ver `BACKUP.md`).
- Se dados reaparecerem: verificar se há triggers ou cron jobs inserindo dados automaticamente.

### 10. UFW inativo e preocupação com firewall
#### Sintomas
- `ufw status` mostra `inactive`
- Preocupação com exposição das portas 8081/8443

#### Causas e Soluções
- **Decisão arquitetural**: UFW permanece inativo porque as portas 80/443 já são gerenciadas pelo Caddy do Hermes Dashboard, e o tráfego interno já está segmentado.
- **Recomendação**: Se ativar UFW, liberar 8081/8443 para a rede local:
  ```bash
  ufw allow from 192.168.88.0/24 to any port 8081
  ufw allow from 192.168.88.0/24 to any port 8443
  ufw enable
  ```
- **Atenção**: Após ativar, verificar se o Hermes Dashboard ainda funciona corretamente (portas 80/443 podem entrar em conflito se não estiverem bem configurados no Caddy).

### 11. Disco quase cheio (93% usado)
#### Sintomas
- `df -h /` mostra ~1,1 G livres de 15 G
- Operações de escrita podem falhar

#### Causas e Soluções
- **Itens preexistentes**: Docker, OpenCode, caches ocupam ~13,9 G dos 15 G.
- **Ações**:
  - Verificar quais diretórios mais cresceram: `du -xh --max-depth=2 / | sort -hr | head -10`
  - Limpar logs antigos: `journalctl --vacuum-time=7d`
  - Remover pacotes desnecessários
  - Migrar para disco maior (atualmente 15G é apertado para produção de longo prazo)
  - O diretório `/opt/mrsupport` ocupa 1,4 M (normal)

### 12. Agente Windows não se conecta
#### Sintomas
- Nenhum computador aparece ou `status: offline` mesmo com máquina ligada
- `pwsh` indisponível no Linux (validação apenas estática)

#### Causas e Soluções
- **Validação estática**: Os scripts PowerShell em `agent/windows/` foram verificados quanto a sintaxe, mas ainda não foram executados em Windows real.
- **Fluxo esperado em Windows**:
  1. Executar `Instalar.ps1` na máquina Windows (como Admin)
  2. Isso cria uma Tarefa Agendada que periodically roda `Test-Payload.ps1`
  3. O agente faz `POST /api/v1/agent/enroll` com o token de instalação
  4. Depois faz `POST /api/v1/agent/ingest` com o token de agente
- **Debugging sem Windows**: Validar JSON payloads contra o schema, verificar se os tokens `msi_` e `msa_` estão corretos, conferir se o hostname/serial correspondem ao que foi cadastrado.
- **Pendência explícita**: Agente real em Windows não testado ainda — documentado como próximo passo.

### 13. Login admin após limpeza de teste
#### Sintomas
- Após rodar `limpar_dados_teste.sql`, o admin deixa de funcionar ou senha não bate

#### Causas e Soluções
- **O admin nunca é removido** pelo script de limpeza (apenas `e2e_temp` usuário e dados associados).
- Se senha não funciona: verificar se o `.env` ainda tem a senha correta (`ADMIN_SENHA`).
- Resetar senha se necessário:
  ```bash
  cd /opt/mrsupport/backend
  .venv/bin/python scripts/criar_admin.py --redefinir-login admin --nao-interativo
  # ou defini MRSUPPORT_ADMIN_SENHA na env e rode sem interação
  ```

### 14. Nginx health endpoint retorna diferente do esperado
#### Sintomas
- `curl -fsS http://192.168.88.253:8081/health` retorna status diferente de 200 ou JSON inválido

#### Causas e Soluções
- Verificar se o serviço mrsupport-api está ativo: `systemctl is-active mrsupport-api`
- Verificar logs: `journalctl -u mrsupport-api --no-pager -n 20`
- Verificar se a porta 8091 está ouvindo: `ss -tlnp | grep 8091`
- Verificar config Nginx: `nginx -t`
- Reiniciar: `systemctl restart mrsupport-api && systemctl reload nginx`

### 15. Headers de segurança duplicados (HTTP vs HTTPS)
#### Sintomas
- Em `http://192.168.88.253:8081/`, headers de segurança podem aparecer ou não
- Em `https://192.168.88.253:8443/`, headers aparecem corretamente

#### Causas e Soluções
- **Já corrigido**: Nginx agora emite headers de segurança apenas em seu contexto; headers de API são emitidos pela própria FastAPI.
- Em HTTP (8081): headers de segurança vêm do Nginx (X-Frame-Options DENY, etc.), HSTS NÃO é enviado (browser ignora HSTS em HTTP).
- Em HTTPS (8443): ambos emitem headers consistentes via `map $scheme $mrsupport_hsts` em `/etc/nginx/conf.d/mrsupport-hsts.conf`.
- Se headers duplicados aparecerem novamente: verificar se não há middleware duplicado ativo no FastAPI.

