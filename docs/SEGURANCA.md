# Mr.Support - Segurança

## Princípios Gerais
- Sem Docker: todas as camadas instaladas nativamente em Ubuntu 24.04
- Senhas e tokens **nunca** em texto puro em código, logs ou arquivos de documentação
- Acesso mínimo necessário (principle of least privilege)

## Autenticação e Autorização

### JWT (HS256)
- Tokens de acesso (`access_token`) com JTI (JWT ID) para revogação
- JTI armazenado como **hash HMAC-SHA256** na tabela `sessoes`, nunca em texto puro
- `TOKEN_PEPPER` (32 hex min) usado para computing do hash: `hash_hmac('sha256', jti, token_pepper)`
- Cookie `mrsupport_session` HttpOnly, Secure (apenas HTTPS)
- Rate limit: 10/min por IP no login, 20/min por token de agente, 300/60s no restante da API

### Login
- POST `/api/v1/auth/login` com JSON `{"login": "...", "senha": "..."}`
- Credenciais via corpo HTTP apenas (nunca em URL, nunca em logs)
- Resposta: `{"access_token": "...", "token_type": "bearer", "perfil": "..."}`
- Login errado: 401, sem token no corpo da resposta

### CSRF
- Mutações (POST/PATCH/DELETE) **exigem** header `X-MrSupport-CSRF: 1` quando feitas sem Bearer token (ex: via cookie)
- GETs e requisições com Bearer Authorization são isentos
- 403 se CSRF ausente/inválido em mutação sem Bearer

## Segredos e Credenciais

### .env (backend)
- Dono: `mrsupport:mrsupport`, permissão **600**
- Contém: `DB_URL`, `SECRET_KEY` (32 hex min), `TOKEN_PEPPER` (32 hex), `ADMIN_SENHA`
- **Nunca** versionado, nunca em código-fonte
- Transferido via stdin (nunca linha de comando); lido apenas pelo processo `mrsupport`

### Tokens de instalação e agente
- `msi_...` (token de instalação): gerado via `/api/v1/admin/install-tokens`, exibido **uma única vez**, guardado apenas como hash HMAC-SHA256 na tabela `tokens_instalacao.token_hash`
- `msa_...` (token de agente): gerado via `/api/v1/agent/enroll`, guardado como hash na tabela `agentes.token_hash`
- **Nunca** impressos em log; revogáveis via Administração
- O valor original nunca persiste após a criação; só consultável por hash

### Senhas
- bcrypt (Work Factor recomendado 12+)
- Nunca armazenadas em texto puro em lugar algum
- `scripts/criar_admin.py` usa `hash_password()` (bcrypt)

## Rede e Acesso

### Nginx
- Portas: 8081 (HTTP) e 8443 (HTTPS) em 0.0.0.0
- **Não alterar portas 80/443**: pertencem ao Caddy do Hermes Dashboard
- TLS: cert autoassinado (365 dias), SAN: mrsupport.local, localhost, IP 192.168.88.253
- O navegador mostrará aviso de "conexão não segura" (cert autoassinado)
- HSTS: apenas em respostas HTTPS via `map $scheme $mrsupport_hsts`
- Headers de segurança: X-Content-Type-Options nosniff, X-Frame-Options DENY, Referrer-Policy, Permissions-Policy, Strict-Transport-Security (HTTPS apenas via conf.d)

### Firewall
- UFW: **inativo** por decisão de arquitetura (não expor serviços desnecessariamente)
- Se ativar: liberar 8081/8443 para rede local somente
- Serviços existentes intactos: hermes-dashboard-caddy-1 (80/443), hermes-dashboard-dashboard-1 (8080), hbbs, hbbr

### Banco de Dados
- Acesso local via TCP 127.0.0.1:5432 apenas
- Usuário `mrsupport` com senha no `.env` (48 hex, gerada aleatoriamente)
- **Nunca** usa autenticação do usuário `postgres` na aplicação
- Conexões vindas de 127.0.0.1 somente (configurado em SQLAlchemy `DATABASE_URL`)

## Auditoria e Logs

### Auditoria
- Toda operação sensível (login, criação, edição, revogação) registrada na tabela `auditoria`
- Campos: `acao`, `usuario_id`, `alvo_tipo`, `alvo_id`, `timestamp`, `ip_origem`
- **Nunca** contém senhas ou tokens em texto puro
- Querível via `/api/v1/admin/auditoria`

### Logs do sistema
- Uvicorn com `--no-access-log` (desativado por padrão)
- Logs estruturados no journald: `journalctl -u mrsupport-api`
- **Proibido** registrar senhas, tokens, segredos em qualquer log
- Middleware `protecao.py` garante que dados sensíveis sejam redigidos

## Hardening Recomendado (pendências)
1. Ativar UFW e limitar 8081/8443 à rede corporativa
2. Obter certificado TLS de CA pública (ou usar certmanager com DNS-01)
3. Mover disco para capacidade maior (< 1,1 G livres atuais)
4. Implementar monitoramento de integridade de arquivos
5. Revisar regra de "nenhum acesso remoto" periodicamente
