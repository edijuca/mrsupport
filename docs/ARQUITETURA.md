# Mr.Support - Arquitetura do Sistema

## Visão Geral
Arquitetura cliente-servidor nativa, sem Docker. Stack: Python/FastAPI + PostgreSQL + Nginx + systemd + React.

## Camadas

### 1. Aplicação (Backend)
- **Framework**: FastAPI 0.119, Uvicorn 0.35 (2 workers)
- **ORM**: SQLAlchemy 2.0.58, Alembic 1.20 para migrations
- **Segurança**: bcrypt (senhas), PyJWT (tokens), HMAC-SHA256 (hash de tokens/IDs)
- **Middleware**: ProtecaoMiddleware (CSRF, rate limit, payload 2 MB, headers de segurança)
- **Endpoints**: `/api/v1/*` (32+ endpoints documentados em CONTRATO_API.md)

### 2. Banco de Dados
- **Sistema**: PostgreSQL 16.15 (nativo, sem Docker)
- **Banco**: `mrsupport`, usuário: `mrsupport` (login próprio, sem acesso `postgres` pela app)
- **Tabelas**: 16 (agentes, alertas, auditoria, clientes, computadores, configuracoes, coletas, eventos_windows, agentes, etc.)
- **Configurações**: 22 parâmetros persistidos (online_minutos, intervalos de coleta, limites CPU/RAM/Disco, retenções)
- **Regras de diagnóstico**: 21 regras configuráveis por categoria/severidade/código
- **Retenção**: coletas 90d, processos 7d, eventos 90d, auditoria 180d, alertas resolvidos 180d

### 3. Serviços (Systemd)
- `mrsupport-api.service`: uvicorn como usuário `mrsupport`, bind `127.0.0.1:8091`
- `mrsupport-maintenance.timer/.service`: diário 03:17 UTC — executa `scripts/manutencao.py`
- `mrsupport-backup.timer/.service`: semanal domingo 02:17 UTC — executa `scripts/backup.sh`

### 4. Proxy Reverso (Nginx 1.24.0)
- Portas: **8081 HTTP** e **8443 HTTPS** (0.0.0.0)
- Proxy para backend em `http://127.0.0.1:8091`
- **Não toca portas 80/443**: pertencem ao Caddy do Hermes Dashboard
- Certificado autoassinado (365 dias, SAN: mrsupport.local, localhost, IP 192.168.88.253)
- Headers de segurança: X-Content-Type-Options nosniff, X-Frame-Options DENY, Referrer-Policy strict-origin-when-cross-origin, Permissions-Policy, Strict-Transport-Security (apenas HTTPS)
- `client_max_body_size 2m`, gzip, cache 30 dias para assets, fallback SPA `try_files $uri $uri/ /index.html`
- Headers duplicados removidos: API emite headers, Nginx os oculta via `proxy_hide_header`

### 5. Frontend
- **Framework**: React + TypeScript + Vite + Tailwind CSS v4 (@tailwindcss/vite)
- **Alias**: `@` resolve para `src/`
- **Páginas**: Login, Dashboard, Computadores, ComputadorDetalhe, Alertas, Inventario, Clientes, Configuracoes, Administracao
- **Componentes UI**: button, badge/StatusBadge, card, input, select, table, dialog Radix, tabs, skeleton, empty-state, page-header, pagination
- **Estados**: dark/light, responsivo, português brasileiro
- **Build**: `npm run build` → `dist/` (2106 módulos transformados)
- Acesso: `/opt/mrsupport/frontend/dist/`

### 6. Agente Windows
- Scripts PowerShell em `agent/windows/`: MrSupport-Agent.ps1, Instalar.ps1, Atualizar.ps1, Desinstalar.ps1, Test-Payload.ps1
- Manual em `docs/AGENTE_WINDOWS.md`
- Fluxo: enroll → token `msa_...` → ingest via `X-MrSupport-Token`
- Diagnóstico por regras configuráveis (tabela `regras_diagnostico`)
- Recomendações em português, baseadas localmente (sem IA externa)

## Integração de Componentes
- Nginx 8081/8443 → FastAPI 127.0.0.1:8091 → PostgreSQL 5432
- Nenhum componente usa Docker
- Firewall UFW inativo (documentado como pendência)
- Disco com 1,1 G livres (93% usado, itens preexistentes)
