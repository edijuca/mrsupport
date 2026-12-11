# Mr.Support — Plataforma de Monitoramento e Gestão de Ativos de TI

Solução completa para inventário, monitoramento e diagnóstico de computadores Windows em redes corporativas. Desenvolvida para equipes de suporte técnico que precisam de visibilidade centralizada, alertas automáticos e diagnóstico remoto sem instalação de agentes pesados.

---

## 🎯 Visão Geral

O **Mr.Support** é uma plataforma web + agente leve para Windows que permite:

- **Inventário automático** de hardware, software, rede e atualizações
- **Monitoramento contínuo** de CPU, RAM, disco, serviços e processos
- **Alertas inteligentes** baseados em regras configuráveis (thresholds, eventos Windows, falhas de apps)
- **Diagnóstico remoto** com recomendações de causa provável e solução
- **Gestão multi-cliente** com isolamento de dados e RBAC (admin/técnico/visualizador)
- **API REST** para integração com outras ferramentas (GLPI, Zabbix, ServiceNow, etc.)

---

## 🏗️ Arquitetura

```
┌─────────────────┐      HTTPS/REST      ┌──────────────────┐
│  Agente Windows │ ◄──────────────────► │   API Backend    │
│  (PowerShell)   │   Coletas periódicas │   (FastAPI)      │
└─────────────────┘                      └────────┬─────────┘
                                                    │
                              ┌─────────────────────┼─────────────────────┐
                              ▼                     ▼                     ▼
                        ┌──────────┐          ┌────────────┐         ┌──────────┐
                        │ PostgreSQL│          │  Redis     │         │  Nginx   │
                        │  (Dados)  │          │  (Cache/   │         │ (Proxy + │
                        └──────────┘          │   Filas)   │         │  SSL)    │
                                              └────────────┘         └──────────┘
                                                    │
                                                    ▼
                                          ┌──────────────────┐
                                          │  Frontend React  │
                                          │  (Vite + TS)     │
                                          └──────────────────┘
```

### Componentes

| Componente | Tecnologia | Descrição |
|------------|------------|-----------|
| **Backend** | FastAPI + SQLAlchemy + Alembic | API REST, autenticação JWT, ingestão de coletas, motor de regras |
| **Frontend** | React 18 + TypeScript + Vite | Dashboard, inventário, detalhes de computador, alertas, administração |
| **Agente Windows** | PowerShell 5.1+ | Coleta WMI/CIM, eventos, serviços, processos, disco, rede, Defender, updates |
| **Banco** | PostgreSQL 15+ | Dados persistentes, migrações versionadas |
| **Cache/Filas** | Redis 7+ | Cache de dashboard, filas de processamento assíncrono |
| **Proxy** | Nginx + Caddy | HTTPS, rate limiting, serve SPA, proxy API |

---

## 📦 Estrutura do Repositório

```
mrsupport/
├── backend/                 # API FastAPI
│   ├── app/
│   │   ├── api/            # Rotas (computadores, alertas, clientes, etc.)
│   │   ├── core/           # Config, database, security, logging
│   │   ├── models/         # SQLAlchemy models
│   │   ├── schemas/        # Pydantic schemas
│   │   └── services/       # Lógica de negócio (ingest, diagnostico, auditoria)
│   ├── migrations/         # Alembic migrations
│   ├── requirements.txt
│   └── .env.example
│
├── frontend/               # React + Vite + TS
│   ├── src/
│   │   ├── components/     # UI components (shadcn-style)
│   │   ├── pages/          # Páginas (Dashboard, Computadores, Alertas, etc.)
│   │   ├── lib/            # API client, formatters, hooks
│   │   └── hooks/
│   ├── package.json
│   └── vite.config.ts
│
├── agents/
│   └── windows/            # Scripts PowerShell do agente
│       ├── Instalar.ps1    # Instalação como serviço agendado
│       ├── Desinstalar.ps1 # Remoção completa
│       ├── Atualizar.ps1   # Auto-atualização do agente
│       ├── MrSupport-Agent.ps1  # Script principal de coleta
│       └── Test-Payload.ps1     # Teste de envio para API
│
├── diagnostico/            # Ferramentas de diagnóstico (MVP)
│   └── MrSupport_Windows_Agent/
│
├── inventario/             # Scripts Python legados de inventário
│   ├── agente.py
│   ├── falhas_windows.py
│   ├── limpeza_temp.py
│   └── update/
│
├── releases/
│   └── windows/            # Binários compilados (.exe, .msi)
│       ├── MrSupportAgente-1.0.0-x64.exe
│       └── MrSupportAgente-1.0.0-x64.msi
│
├── scripts/                # Utilitários de manutenção
│   ├── backup.sh
│   └── e2e_test.py
│
├── docs/                   # Documentação técnica
│   ├── ARQUITETURA.md
│   ├── API.md
│   ├── INSTALACAO.md
│   ├── AGENTE_WINDOWS.md
│   ├── SEGURANCA.md
│   └── ...
│
├── docker-compose.yml      # Stack completa (opcional)
├── .gitignore
└── README.md
```

---

## 🚀 Instalação Rápida (Docker Compose)

```bash
# 1. Clone o repositório
git clone https://github.com/edijuca/mrsupport.git
cd mrsupport

# 2. Configure variáveis de ambiente
cp backend/.env.example backend/.env
# Edite backend/.env com suas credenciais (DB, JWT_SECRET, etc.)

# 3. Suba a stack
docker-compose up -d

# 4. Acesse
# Frontend: https://localhost (ou IP do servidor)
# API Docs: https://localhost/api/docs
```

### Variáveis principais (`backend/.env`)

```env
DATABASE_URL=postgresql://user:pass@db:5432/mrsupport
REDIS_URL=redis://redis:6379/0
JWT_SECRET=gere-uma-chave-forte-com-openssl-rand-base64-32
JWT_ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=60
API_BASE_URL=/api/v1
CORS_ORIGINS=https://seu-dominio.com
```

---

## 💻 Instalação do Agente Windows

### Via PowerShell (recomendado)

```powershell
# Baixe e execute como Administrador
iwr -useb https://seu-servidor/releases/windows/MrSupportAgente-1.0.0-x64.exe -OutFile agent.exe
.\agent.exe --token SEU_TOKEN_INSTALACAO --server https://seu-servidor
```

### Via Scripts PowerShell (código fonte)

```powershell
# Copie a pasta agents/windows para a máquina alvo
# Execute como Administrador:
.\Instalar.ps1 -Token "SEU_TOKEN" -ServerUrl "https://seu-servidor"
```

**O que o instalador faz:**
1. Cria pasta `C:\Program Files\MrSupport\`
2. Copia `MrSupport-Agent.ps1` e dependências
3. Cria tarefa agendada (executa a cada 15 min, SYSTEM)
4. Configura firewall se necessário
5. Primeira coleta imediata

---

## 🖥️ Funcionalidades do Frontend

| Página | Descrição |
|--------|-----------|
| **Dashboard** | Resumo geral: computadores online/offline, alertas críticos, médias de CPU/RAM, gráfico de série temporal |
| **Computadores** | Lista paginada, filtros por status/cliente, busca por hostname |
| **Detalhe do Computador** | 10 abas: Resumo, Hardware/SO, Discos, Rede, Serviços, Processos, Eventos, Alertas, Histórico, **Diagnóstico e Saúde** |
| **Alertas** | Lista unificada, filtros por severidade/status, alteração de status em lote |
| **Inventário** | Agrupado por fabricante, SO, cliente; exportação CSV |
| **Clientes** | CRUD de clientes, vinculação de computadores |
| **Administração** | Usuários, tokens de instalação, agentes revogados, auditoria |
| **Configurações** | Regras de diagnóstico, thresholds, integrações |

---

## 🔧 Regras de Diagnóstico (Motor de Alertas)

O backend avalia regras a cada coleta. Exemplos nativos:

| Código | Categoria | Gatilho | Severidade |
|--------|-----------|---------|------------|
| `HIGH_CPU` | Processador | CPU > 90% por 3 coletas | Crítico |
| `HIGH_RAM` | Memória | RAM > 90% | Crítico |
| `LOW_DISK` | Armazenamento | Disco livre < 10% | Crítico |
| `CRITICAL_EVENT` | Windows | Event ID 41, 6008, 1001 (kernel-power) | Crítico |
| `APP_REPEATED_FAILURE` | Aplicativos | Mesmo app falha 3x em 1h | Atenção |
| `SERVICE_STOPPED` | Serviços | Serviço crítico parado | Crítico |
| `DEFENDER_DISABLED` | Segurança | Real-time protection off | Atenção |
| `NO_COMMUNICATION` | Comunicação | > 2h sem coleta | Atenção |

**Regras são editáveis** em Configurações → Regras de Diagnóstico (ativar/desativar, mudar severidade, parâmetros).

---

## 🔐 Segurança

- **Autenticação**: JWT (access token 60min, refresh via re-login)
- **Senhas**: bcrypt (cost 12)
- **API**: Rate limiting (100 req/min por IP), headers de segurança (CSP, HSTS, X-Frame-Options)
- **Agente**: Token de instalação de uso único, expiração configurável, revogação imediata
- **RBAC**: 3 perfis — Admin (tudo), Técnico (leitura/escrita operacional), Visualizador (somente leitura)
- **Auditoria**: Log imutável de ações sensíveis (login, alteração de alerta, criação de usuário)

---

## 📚 Documentação

- [Arquitetura](docs/ARQUITETURA.md) — Diagrama detalhado, fluxos de dados, decisões técnicas
- [API Reference](docs/API.md) — Endpoints, schemas, códigos de erro, exemplos curl
- [Instalação Completa](docs/INSTALACAO.md) — Pré-requisitos, Docker, systemd, Nginx, backup/restore
- [Agente Windows](docs/AGENTE_WINDOWS.md) — Instalação, atualização, troubleshooting, logs
- [Segurança](docs/SEGURANCA.md) — Hardening, rotação de chaves, LGPD
- [Troubleshooting](docs/TROUBLESHOOTING.md) — Problemas comuns e soluções

---

## 🛠️ Desenvolvimento

### Backend
```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# configure .env
alembic upgrade head
uvicorn app.main:app --reload
```

### Frontend
```bash
cd frontend
npm install
npm run dev
# http://localhost:5173
```

### Testes
```bash
# Backend
cd backend && pytest -v

# Frontend
cd frontend && npm run test

# E2E
python scripts/e2e_test.py
```

---

## 📄 Licença

Proprietário — Uso interno autorizado para a equipe de TI. Redistribuição não permitida.

---

## 🤝 Contribuição

1. Fork do repositório
2. Branch: `feature/nova-funcionalidade` ou `fix/correcao-bug`
3. Commit semântico: `feat: adiciona filtro por cliente no dashboard`
4. PR com descrição clara e screenshots se UI

---

## 📞 Suporte

- **Issues**: [GitHub Issues](https://github.com/edijuca/mrsupport/issues)
- **Email**: suporte@mrsupport.local
- **Documentação**: Pasta `docs/` deste repositório

---

**Versão atual**: 1.0.0  
**Última atualização**: Dezembro 2026  
**Compatibilidade**: Windows 10/11, Server 2016+, PostgreSQL 15+, Redis 7+