# Mr.Support - Changelog

## Versão 1.0.0 - 01/12/2026

### Novos recursos implantados
- **Backend FastAPI** completo com 32+ endpoints `/api/v1/*`
- **PostgreSQL 16.15** nativo, banco `mrsupport`, usuário dedicado
- **Alembic migrations** (0001_initial) com 16 tabelas, 21 regras de diagnóstico, 22 configurações
- **Nginx 1.24.0** como proxy reverso nas portas 8081/8443
- **Certificado TLS autoassinado** (365 dias, SAN mrsupport.local/localhost/IP 192.168.88.253)
- **Systemd services**: mrsupport-api, mrsupport-maintenance (diário 03:17), mrsupport-backup (semanal domingo 02:17)
- **Frontend React** + TypeScript + Vite + Tailwind CSS v4 (2106 módulos, build bem-sucedido)
- **Agente PowerShell** Windows (5 scripts + manual em Português Brasileiro)
- **Autenticação JWT** com HS256, JTI revogável via hash HMAC-SHA256 + pepper
- **Rate limiting**: 10/min login, 20/min agente, 300/60s resto da API
- **Payload máximo**: 2 MB (bloqueado 413 por middleware + Nginx)
- **CSRF protection**: header `X-MrSupport-CSRF: 1` obrigatório em mutações sem Bearer
- **Backup semanal** com retenção 14 dias (pg_dump + código + configs + TLS)
- **E2E test suite** completa: 45 verificações cobrindo health, auth, clientes, tokens, enroll, ingest, dashboard, series, diagnóstico, computadores, alertas, inventário, configurações, auditoria, CSRF, payload limit, HTTP/HTTPS, headers de segurança

### Bugs corrigidos durante a implantação

1. **`db.func` não existe em `sqlalchemy.orm.Session`** (corrigido em 01/12/2026)
   - Endpoints de `clientes.py` e `alertas.py` usavam `db.func.count()` e `db.func.lower()` via `Session.func`
   - **Fix**: importado `from sqlalchemy import func` e usado `func.count()`, `func.lower()` diretamente
   - Arquivos alterados: `backend/app/api/clientes.py`, `backend/app/api/alertas.py`

2. **`can't compare offset-naive and offset-aware datetimes`** (corrigido em 01/12/2026)
   - Comparações de datetime misturando `datetime.now()` (sem fuso) com colunas de timestamp com `timezone=True`
   - **Fix**: criado `app/core/datas.py` com função `utc()` padronizada; substituído `datetime.now()` por `utc.now()` em `deps.py`, `agent.py`, `admin.py`

3. **CSRF 403 em `test_login_e_sessao`** (corrigido em 01/12/2026)
   - Rota `/api/v1/auth/login` não estava isenta de verificação de CSRF no middleware
   - **Fix**: rota de login adicionada à isenção de CSRF no `ProtecaoMiddleware`
   - Arquivo alterado: `backend/app/middleware/protecao.py`

4. **`NOT NULL constraint failed: auditoria.id`** (corrigido em 01/12/2026)
   - Tabelas de modelo usavam `id = Column(Integer, primary_key=True)` que falha em SQLite por não ser BigInteger
   - **Fix**: `id = Column(BigInteger().with_variant(Integer, "sqlite"), primary_key=True)` em 6 tabelas
   - Arquivo alterado: `backend/app/models/models.py`

5. **Lifespan + sessionLocal mismatch em testes** (corrigido em 01/12/2026)
   - Lifespan falso nos testes não compatível com `SessionLocal` usada pelo `ProtecaoMiddleware`
   - **Fix**: fixture `client` substitui `app.core.database.SessionLocal` por sessionmaker da engine de teste; `autouse` session fixture gerencia isso

6. **Floats em campos de bytes em payloads de teste** (corrigido em 01/12/2026)
   - Payloads de ingest usavam `float` em campos `*_bytes` que causam falha de validação Pydantic (esperam `int`)
   - **Fix**: convertido todos os `float` para `int` nos payloads (ex: `7 * 1024**3` em vez de `7.0 * 1024**3`)

7. **Headers de segurança duplicados (backend + Nginx)** (corrigido em 01/12/2026)
   - Ambos o middleware FastAPI e o Nginx definiam `X-Content-Type-Options`, `X-Frame-Options`, etc.
   - **Fix**: Nginx now hides headers it doesn't emit via `proxy_hide_header`; API still emits its own for internal calls; static SPA assets get headers from Nginx only

8. **Bug no e2e_test.py — checagem de alertas do computador** (corrigido em 01/12/2026)
   - Script verificava `detalhe.get("alertas", [])` mas `computador_json` devolve apenas `alertas_ativos`/`alertas_criticos`
   - **Fix**: agora chama `/api/v1/computadores/{id}/alertas` e usa `alertas_pc` list; assertion ajustada para reusabilidade em rodagens múltiplas

9. **`db.func` em endpoints admin/clientes/alertas** (corrigido antes do acima)
   - Mesmo bug #1 — descoberto primeiro durante desenvolvimento dos scripts de teste

### Status atual (01/12/2026)
- Todos os serviços ativos: `mrsupport-api`, `nginx`, `postgresql`, `mrsupport-maintenance.timer`, `mrsupport-backup.timer`
- Suíte backend: 20 passed com pytest (em processo de recriação dos testes em `backend/tests/`)
- E2E test: 45/45 aprovadas contra servidor real
- Dados de teste removidos do banco (limpeza via `scripts/limpar_dados_teste.sql`)
- UFW inativo (decisão arquitetural)
- Disco: 1,1 G livres de 15 G (93% usado — monitorar)
- Certificado: autoassinado, navegador avisará (sem domínio público)
- Firewall: não alterado; 8081/8443 expostos em 0.0.0.0 na rede local

### Próximos passos pendentes
1. Recriar suíte de testes completos em `backend/tests/` (conftest.py + test_api.py + test_diagnostico.py + test_seguranca.py)
2. Testar agente PowerShell em Windows real (pendência de ambiente)
3. Monitorar espaço em disco (projeção: ~1,1 G livres pode não ser suficiente para crescimento a longo prazo)
4. Considerar ativar UFW com regras limitadas a 192.168.88.0/24 para 8081/8443
5. Obter certificado TLS de CA pública se exigir domínio público (hoje é autoassinado)
6. Implementar monitoramento de saúde ativo e alertas automáticos
