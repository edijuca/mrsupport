# Mr.Support — Contrato v1 (fonte única da verdade)

Base da API: `/api/v1`. Todo o JSON é UTF-8. Datas em ISO-8601 com timezone (`Z` ou `+00:00`).
A API roda atrás do Nginx em `/` (frontend) e `/api` (backend), mesma origem.

## Autenticação

- Admin: `POST /auth/login` com `{"login":"...","senha":"..."}` → `{"access_token":"...","token_type":"bearer","expires_in":28800,"usuario":{...}}`.
  Também define cookie HttpOnly `mrsupport_session` (`SameSite=Strict`, `Secure` somente quando a requisição é HTTPS).
- `POST /auth/logout`, `GET /auth/me`.
- Requisições autenticadas usam cookie **ou** `Authorization: Bearer <token>`.
- **CSRF**: quando autenticado por cookie, métodos POST/PATCH/PUT/DELETE exigem header `X-MrSupport-CSRF: 1`.
  Com Bearer, o header não é necessário.
- Agente: header `X-MrSupport-Token: msa_...` (token individual). Nunca enviar token em query string.
- Instalação: header `X-MrSupport-Install-Token: msi_...`.

## Status / severidades

- Computador `status`: `online` | `offline` | `atencao` | `critico` (derivado: comunicação ≤ 10 min = online;
  alerta crítico aberto = crítico; alerta não crítico aberto = atenção; > 10 min = offline).
- Alerta `severidade`: `info` | `atencao` | `critico`.
- Alerta `status`: `aberto` | `em_analise` | `resolvido` | `ignorado`.
- Evento `nivel`: `critical` | `error` | `warning` | `info`.

## Endpoints administrativos (Bearer/cookie + perfil `admin` ou `tecnico`)

| Método | Rota | Descrição |
|---|---|---|
| GET | `/dashboard/resumo` | KPIs: total_computadores, online, offline, atencao, critico, alertas_abertos, alertas_criticos, cpu_media, ram_media, discos_criticos, ultimas_ocorrencias[] |
| GET | `/dashboard/series?horas=24&metrica=cpu\|ram\|alertas\|computadores` | `{"metrica":..., "pontos":[{"rotulo":"14:00","valor":42.5}], "unidade":"%"}` |
| GET | `/computadores?busca=&cliente_id=&status=&ordenar=&direcao=&pagina=1&por_pagina=20` | `{"itens":[...],"total":n,"pagina":1,"por_pagina":20,"paginas":n}` |
| GET | `/computadores/{id}` | detalhe completo (inventário + última coleta + contadores) |
| PATCH | `/computadores/{id}` | `{nome_amigavel, cliente_id, localizacao, observacoes, status}` |
| GET | `/computadores/{id}/metricas?horas=24` | `{"pontos":[{"coletado_em","cpu_percent","ram_percent","disco_livre_min_percent"}]}` |
| GET | `/computadores/{id}/coletas?pagina=1&por_pagina=20` | histórico de coletas |
| GET | `/computadores/{id}/eventos?pagina=1&por_pagina=20` | eventos Windows |
| GET | `/computadores/{id}/processos` | últimos processos |
| GET | `/computadores/{id}/servicos` | últimos serviços |
| GET | `/computadores/{id}/alertas` | alertas do computador |
| GET | `/alertas?computador_id=&severidade=&categoria=&status=&de=&ate=&pagina=1&por_pagina=20` | lista paginada |
| GET | `/alertas/resumo` | contadores por status/severidade |
| GET | `/alertas/{id}` | detalhe do alerta |
| PATCH | `/alertas/{id}` | `{status, responsavel}` |
| GET | `/inventario/resumo` | contagens por fabricante, SO e cliente |
| GET/POST | `/clientes` | lista / cria (`{nome, descricao, ativo}`) |
| GET/PATCH/DELETE | `/clientes/{id}` | detalhe / edição / inativação (soft delete) |
| GET/POST | `/admin/usuarios` | lista / cria (`{nome, login, email, senha, perfil}`) |
| PATCH | `/admin/usuarios/{id}` | `{nome, email, perfil, ativo}` |
| POST | `/admin/install-tokens` | `{cliente_id, descricao, validade_horas}` → `{id, token, expira_em}` (**token exibido uma única vez**) |
| GET | `/admin/install-tokens` | lista sem valores de token |
| POST | `/admin/install-tokens/{id}/revogar` | revoga |
| GET | `/admin/agentes` | lista agentes (prefixo do token, versão, última comunicação, revogado) |
| POST | `/admin/agentes/{id}/revogar` | revoga agente |
| GET | `/admin/auditoria?acao=&usuario_id=&de=&ate=&pagina=1&por_pagina=50` | logs de auditoria |
| GET | `/configuracoes` | configurações atuais (thresholds, retenção, janela online, intervalo) |
| PATCH | `/configuracoes` | atualiza chaves permitidas |
| GET | `/configuracoes/regras` | regras de diagnóstico (código, categoria, severidade, ativa, parâmetros) |
| PATCH | `/configuracoes/regras/{codigo}` | `{ativa, severidade, parametros}` |

## Endpoints do agente

### `POST /agent/enroll`
Header: `X-MrSupport-Install-Token`. Corpo:
```json
{
  "sistema": {
    "hostname": "PC-01", "serial": "ABC123", "fabricante": "Dell Inc.",
    "modelo": "OptiPlex 7090", "sistema_operacional": "Windows 10 Pro",
    "versao": "10.0", "build": "19045", "arquitetura": "64-bit", "dominio": "EMPRESA"
  },
  "agente": {"versao": "1.0.0"}
}
```
Resposta: `{"agent_id": 1, "computador_id": 1, "token": "msa_...", "intervalo_coleta_segundos": 300}`.
O token individual é exibido **apenas nesta resposta**.

### `POST /agent/ingest`
Header: `X-MrSupport-Token`. Corpo (máx. 2 MB):
```json
{
  "schema_version": "1.0",
  "coletado_em": "2026-11-30T14:00:00Z",
  "agente": {"versao": "1.0.0", "hostname": "PC-01"},
  "sistema": {
    "hostname": "PC-01", "nome_amigavel": null, "fabricante": "Dell Inc.",
    "modelo": "OptiPlex 7090", "serial": "ABC123",
    "sistema_operacional": "Windows 10 Pro", "versao": "10.0", "build": "19045",
    "arquitetura": "64-bit", "dominio": "EMPRESA", "usuario_execucao": "SYSTEM",
    "uptime_segundos": 123456, "ultima_inicializacao": "2026-11-28T09:00:00Z"
  },
  "cpu": {"modelo": "Intel Core i7", "nucleos": 8, "threads": 16, "utilizacao_percent": 42.5},
  "memoria": {"total_bytes": 17179869184, "utilizada_bytes": 12884901888,
              "livre_bytes": 4294967296, "percentual_utilizada": 75.0},
  "discos_fisicos": [{"modelo": "Samsung SSD", "capacidade_bytes": 512000000000,
                      "status_saude": "OK", "midia_tipo": "SSD"}],
  "volumes": [{"unidade": "C:", "nome_volume": "OS", "sistema_arquivos": "NTFS",
               "capacidade_bytes": 512000000000, "espaco_livre_bytes": 51200000000,
               "percentual_livre": 10.0}],
  "rede": {"ip": "192.168.88.10", "mac": "00:11:22:33:44:55",
           "dns": ["8.8.8.8"], "gateway": "192.168.88.1", "dhcp": true,
           "interfaces": [{"nome":"Ethernet","status":"Up","velocidade_mbps":1000}]},
  "processos": [{"nome":"chrome.exe","pid":1234,"memoria_bytes":524288000,"cpu_percent":3.2}],
  "servicos": [{"nome":"wuauserv","nome_amigavel":"Windows Update","estado":"Stopped",
                "tipo_inicializacao":"Automatic","critico":true}],
  "eventos": [{"log":"System","origem":"EventLog","event_id":6008,"nivel":"error",
               "mensagem":"O sistema foi desligado inesperadamente.","event_record_id":12345,
               "timestamp":"2026-11-30T08:12:00Z"}],
  "temporarios": [{"caminho":"C:\\Windows\\Temp","quantidade_arquivos":120,"bytes":536870912}],
  "defender": {"antivirus_enabled": true, "real_time_enabled": true,
               "assinaturas_atualizadas": true, "ultima_atualizacao_assinaturas": "2026-11-30T07:00:00Z"},
  "atualizacoes": [{"titulo":"KB5034441","instalada_em":"2026-11-29T03:00:00Z","kb":"KB5034441"}],
  "dados_adicionais": {}
}
```
Resposta: `{"recebido": true, "computador_id": 1, "coleta_id": 123, "alertas_criados": 2,
"eventos_novos": 1, "servidor_em": "2026-11-30T14:00:05Z"}`.
Erros: `400` JSON inválido/schema, `401` token inválido/revogado, `413` payload > 2 MB, `429` rate limit.

## Identidade do computador

Ordem de resolução: (1) `agentes.computador_id` vinculado no enroll; (2) serial igual;
(3) hostname igual; (4) criar novo. Se serial mudar com mesmo hostname, atualiza serial e registra em auditoria
interna (`dados_adicionais`). Nunca duplicar por mudança de hardware.

## Regras de diagnóstico (motor separado em `app/services/diagnostico.py`)

Códigos iniciais: `DISCO_CRITICO` (<5%), `DISCO_BAIXO` (<10%), `DISCO_ATENCAO` (<20%),
`DISCO_REDUCAO_ANORMAL` (queda > 10 p.p. vs coleta anterior), `DISCO_FALHA_LEITURA`,
`MEMORIA_CRITICA` (>95%), `MEMORIA_ALTA` (>90%), `MEMORIA_TENDENCIA` (3 coletas >85%),
`CPU_CRITICO` (>95% em 3 coletas), `CPU_ALTO` (>90% em 3 coletas),
`EVENTO_CRITICO`, `EVENTO_RECORRENTE` (>=3 ocorrências do mesmo evento),
`REINICIO_INESPERADO` (event 6008), `SERVICO_CRITICO_PARADO`, `REDE_SEM_GATEWAY`,
`REDE_IP_AUSENTE`, `REDE_MUDANCA_IP`, `DEFENDER_DESATIVADO`, `DEFENDER_TEMPO_REAL_DESATIVADO`,
`DEFENDER_ASSINATURAS_DESATUALIZADAS`, `TEMPORARIOS_GRANDES`.
Cada diagnóstico: `codigo, categoria, severidade, titulo, descricao, evidencias, causa_provavel,
recomendacao, criado_em, computador_id`. Deduplicação: não criar alerta repetido aberto/em_analise
com mesma chave em até 24h; incrementar `ocorrencias` e atualizar evidências.

## Configurações padrão (chaves em `configuracoes`)

`online_minutos=10`, `intervalo_coleta_segundos=300`, `limite_cpu_atencao=90`, `limite_cpu_critico=95`,
`limite_ram_atencao=90`, `limite_ram_critico=95`, `disco_atencao_percent=20`, `disco_baixo_percent=10`,
`disco_critico_percent=5`, `retencao_coletas_dias=90`, `retencao_processos_dias=7`,
`retencao_eventos_dias=90`, `retencao_auditoria_dias=180`, `max_payload_bytes=2097152`,
`rate_agent_por_minuto=20`, `rate_login_por_minuto=10`.

## Retenção

Rotina `scripts/manutencao.py` (executada por timer systemd): remove coletas > 90d, processos > 7d,
eventos > 90d, auditoria > 180d, sessões expiradas/revogadas, install tokens expirados/revogados há >30d.
**Nunca remove alertas não resolvidos.** Registra em `manutencao_log`.

## Portas no servidor (conflito preexistente)

80/443 pertencem ao container Caddy do Hermes Dashboard — **não alterar**.
Mr.Support: HTTP `8081`, HTTPS `8443` (certificado autoassinado preparado), API sob `/api/v1`.
UFW está inativo e deve permanecer inativo (não desabilitar nem criar regras que quebrem serviços existentes).
