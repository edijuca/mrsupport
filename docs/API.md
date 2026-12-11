# Mr.Support - Documentação da API

## Base URL
- **HTTP**: `http://192.168.88.253:8081/api/v1/`
- **HTTPS**: `https://192.168.88.253:8443/api/v1/`
- **Interno**: `http://127.0.0.1:8091/` (somente para proxy Nginx)

## Prefixo
Todos os endpoints começam com `/api/v1/`. Veja `docs/CONTRATO_API.md` para contratos formais (payloads, schemas, status codes).

## Health Check
| Método | Endpoint | Descrição | Auth |
|--------|----------|-----------|------|
| GET | `/health` | Status do serviço `{"status":"ok","servico":"mrsupport-api","versao":"1.0.0"}` | Não |

## Autenticação

### POST /auth/login
- **Body**: `{"login": "admin", "senha": "..."}`
- **Success**: `{"access_token": "...", "token_type": "bearer", "perfil": "admin"}`
- **Fail**: 401, `{"detail": "Credenciais inválidas"}`

### GET /auth/me
- **Header**: `Authorization: Bearer <token>`
- **Success**: `{"login": "admin", "perfil": "admin", ...}`
- **Fail**: 401

### POST /auth/logout
- **Header**: `Authorization: Bearer <token>` + `X-MrSupport-CSRF: 1`
- **Success**: 200
- **Effect**: sessão revogada; GET /auth/me agora retorna 401

## Clientes

### GET /clientes
- **Header**: `Authorization: Bearer <token>`
- **Retorna**: `{itens: [...], total: N}`

### POST /clientes
- **Body**: `{"nome": "Nome do Cliente"}`
- **Header**: `X-MrSupport-CSRF: 1` (se sem Bearer) ou Bearer (se com Bearer)
- **Success**: 201
- **Fail**: 403 se CSRF ausente, 409 se login duplicado

## Computadores

### GET /computadores
- **Header**: `Authorization: Bearer <token>`
- **Retorna**: `{itens: [{id, hostname, status, ...}], total: N}`

### GET /computadores/{id}
- **Header**: `Authorization: Bearer <token>`
- **Retorna**: detalhes do computador incluindo `ultima_coleta`, total_coletas

### GET /computadores/{id}/metricas?horas=24
- **Header**: `Authorization: Bearer <token>`
- **Retorna**: série temporal de pontos `{timestamp, value}`

### GET /computadores/{id}/alertas
- **Header**: `Authorization: Bearer <token>`
- **Retorna**: `{itens: [{codigo, severidade, mensagem, status, ...}], total: N}`

### PATCH /computadores/{id}
- **Body**: `{"nome_amigavel": "Novo Nome"}`
- **Header**: `Authorization: Bearer <token>` + `X-MrSupport-CSRF: 1`
- **Sucesso**: 200, computador atualizado

## Alertas

### GET /alertas
- **Header**: `Authorization: Bearer <token>`
- **Retorna**: `{itens: [{codigo, severidade, mensagem, status, responsavel, ...}], total: N}`
- **Códigos exemplo**: DISCO_CRITICO, SERVICO_CRITICO_PARADO, DEFENDER_DESATIVADO, REINICIO_INESPERADO

### GET /alertas/resumo
- **Header**: `Authorization: Bearer <token>`
- **Retorna**: `{criticos: N, abertos: N, em_analise: N, resolvidos: N}`

### PATCH /alertas/{id}
- **Body**: `{"status": "em_analise", "responsavel": "Técnico"}`
- **Header**: `Authorization: Bearer <token>` + `X-MrSupport-CSRF: 1`
- **Sucesso**: 200, status alterado

## Diagnóstico e Regras

### GET /regras-diagnostico (admin)
- Lista todas as 21 regras configuráveis

### PATCH /configuracoes
- **Body**: `{"valores": {"online_minutos": 10, "intervalo_coleta_segundos": 300, ...}}`
- **Header**: `Authorization: Bearer <token>` + `X-MrSupport-CSRF: 1`
- **Sucesso**: 200, `{alteradas: N}`

## Administração

### GET /admin/agentes
- **Header**: `Authorization: Bearer <token>`
- **Retorna**: lista de agentes; **`"token"` nunca aparece** em nenhum item

### GET /admin/usuarios
- **Header**: `Authorization: Bearer <token>`
- **Retorna**: `{itens: [...], total: N}` (sem senhas em campo algum)

### POST /admin/usuarios
- **Body**: `{"nome": "...", "login": "...", "email": "...", "perfil": "...", "senha": "..."}`
- **Header**: `Authorization: Bearer <token>` + `X-MrSupport-CSRF: 1`
- **Sucesso**: 201, senha **não devolvida** no corpo da resposta

### POST /admin/usuarios/{id}/redefinir-senha
- **Body**: `{"nova_senha": "..."}` ou via fluxo `--redefinir-login`
- **Header**: `Authorization: Bearer <token>` + `X-MrSupport-CSRF: 1`
- **Sucesso**: 200, sessões ativas revogadas

### POST /admin/install-tokens
- **Body**: `{"cliente_id": N, "descricao": "...", "validade_horas": 24}`
- **Header**: `Authorization: Bearer <token>` + `X-MrSupport-CSRF: 1`
- **Sucesso**: 201, `{"token": "msi_...", "id": N}`
- **Importante**: Token **apenas uma vez** na resposta; gravado como hash após isso.

### POST /admin/install-tokens/{token_id}/revogar
- **Header**: `Authorization: Bearer <token>` + `X-MrSupport-CSRF: 1`
- **Sucesso**: 200, token inutilizado; não aparece mais em listagem

### GET /admin/auditoria
- **Header**: `Authorization: Bearer <token>`
- **Retorna**: `{itens: [{acao, usuario_id, alvo_tipo, alvo_id, timestamp, ...}], total: N}`

## Rate Limiting (por IP / token)
- Login: 10/min por IP
- Agente (ingest): 20/min por token de agente
- Resto da API: 300/60s por IP
- Payload máximo: 2 MB (bloqueado com 413 por middleware + Nginx `client_max_body_size 2m`)

## Códigos de Erro Comuns
- **401**: Não autenticado (sem token ou token inválido)
- **403**: CSRF ausente/inválido em mutação sem Bearer
- **409**: Recurso já existe (login/email duplicado, token já existe)
- **413**: Payload acima do limite (2 MB)
- **422**: Dados de validação inválidos (Pydantic)
- **500**: Erro interno (consultar logs do journald)
