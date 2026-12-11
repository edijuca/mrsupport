# Agente Windows — Mr.Support

Documentação operacional do agente Windows. O contrato da API é `/tmp/opencode/mrsupport/CONTRACT.md` (fonte única da verdade). O agente usa **apenas** `POST /api/v1/agent/enroll` e `POST /api/v1/agent/ingest`.

## 1. Pré-requisitos

- Windows 10/11 ou Windows Server 2012 R2+ com **Windows PowerShell 5.1** (não requer PowerShell 7).
- Executar instalação/atualização/remoção em sessão **elevada** (Administrador).
- Acesso de rede ao servidor Mr.Support na URL configurada (`server_url`).
  - Exemplos: `https://srvmrsupport:8443` ou `https://suporte.empresa.local/api/v1`. Se a URL não terminar em `/api/v1`, o agente acrescenta esse sufixo automaticamente.
- Certificado TLS confiável. Se o servidor usar o certificado autoassinado preparado para `8443`, instale a CA/certificado no armazenamento de raiz confiável do cliente **ou** configure `certificate_thumbprint` no `config.json` para fixação (pinning). O agente **nunca desativa** a validação TLS.
- Módulo `ScheduledTasks` (presente no Windows 8/Server 2012+).
- Módulo do Microsoft Defender (`Get-MpComputerStatus`) é opcional; se indisponível, o agente usa `root\SecurityCenter2` e registra o fato no log, sem inventar valores.

Limites observados por padrão (todos configuráveis em `config.json`): timeout de 30 s, no máximo 3 tentativas com backoff, no máximo 10 processos, no máximo 100 eventos, payload abaixo de 2 MB (`2097152` bytes) e log com rotação em 5 MB.

## 2. Como gerar o token de instalação no painel

O token de instalação começa com `msi_` e **é exibido uma única vez**.

1. No painel administrativo, entre com um usuário de perfil `admin` ou `tecnico`.
2. Vá em **Administrador → Tokens de instalação → Novo token**.
3. Informe o **cliente**, uma **descrição** (ex.: `Notebook fiscal — 3º andar`) e a **validade em horas**.
4. Copie o valor `msi_...` imediatamente e guarde-o em local seguro temporário. Ele não poderá ser consultado depois.

Alternativa via API (Bearer, portanto sem header CSRF):

```bash
curl -X POST https://servidor:8443/api/v1/admin/install-tokens \
  -H "Authorization: Bearer <access_token>" \
  -H "Content-Type: application/json" \
  -d '{"cliente_id":1,"descricao":"Instalacao inicial","validade_horas":24}'
# {"id":1,"token":"msi_...","expira_em":"..."}
```

Se o token expirar ou for revogado, o enroll falha com HTTP 401/403; gere outro.

## 3. Instalação passo a passo

1. Copie o conteúdo de `agent/windows/` para uma pasta local do administrador (ex.: `C:\Temp\mrsupport-agent`).
2. Abra **PowerShell como Administrador** e entre na pasta.
3. Execute:

```powershell
.\Instalar.ps1 -ServerUrl "https://srvmrsupport:8443"
```

   O script solicitará o token de instalação com `Read-Host -AsSecureString` (o valor não aparece na tela nem em logs). Para automatizar sem prompt, use `-InstallToken (Read-Host -AsSecureString "Token")`.

4. O script executa, nesta ordem:
   - valida elevamento;
   - cria `%ProgramData%\MrSupport` e `%ProgramData%\MrSupport\logs` com ACL restrita (SYSTEM e Administradores apenas);
   - cria `config.json` (se já existir, preserva e completa chaves ausentes);
   - copia `MrSupport-Agent.ps1` para `%ProgramData%\MrSupport\`;
   - faz o enroll (`POST /api/v1/agent/enroll` com `X-MrSupport-Install-Token`), recebe o token individual `msa_...` e o grava criptografado em `token.enc`;
   - registra/atualiza a tarefa `MrSupport-Coleta`.

5. Confira a saída final: estado da tarefa, intervalo efetivo (devolvido pelo servidor) e `computador_id`. O token individual **não** é exibido.

Parâmetros úteis:

| Parâmetro | Descrição |
|---|---|
| `-ServerUrl` | URL base; se omitido, é solicitada. |
| `-ConfigPath` | Caminho alternativo do `config.json` (padrão: `%ProgramData%\MrSupport\config.json`). |
| `-ClienteId` | `cliente_id` opcional gravado no config (o corpo do enroll segue exatamente o contrato e não o inclui). |
| `-IntervaloSegundos` | Intervalo inicial da tarefa (mínimo 60, padrão 300). O servidor pode devolver outro valor no enroll. |
| `-InstallToken` | Token `msi_` como `SecureString` ou string; nunca é logado. |
| `-VerboseLog` | Espelha logs no console. |

## 4. Configuração, token e logs

Tudo fica em `%ProgramData%\MrSupport` (por padrão `C:\ProgramData\MrSupport`):

| Arquivo | Conteúdo |
|---|---|
| `config.json` | `server_url`, `cliente_id` (opcional), `intervalo_coleta_segundos`, `timeout_segundos`, `max_tentativas`, `max_processos`, `max_eventos`, `max_payload_bytes`, `max_log_bytes`, `servicos_criticos`, `certificate_thumbprint`, `log_path`, `token_path`. |
| `token.enc` | Token individual **criptografado** (texto hexadecimal). Nunca contém o token em claro. |
| `MrSupport-Agent.ps1` | Cópia instalada executada pela tarefa agendada. |
| `logs\agent.log` | Log operacional; rotação simples para `.1` e `.2` ao atingir 5 MB. |

Exemplo de `config.json`:

```json
{
  "server_url": "https://srvmrsupport:8443",
  "cliente_id": null,
  "intervalo_coleta_segundos": 300,
  "timeout_segundos": 30,
  "max_tentativas": 3,
  "max_processos": 10,
  "max_eventos": 100,
  "max_payload_bytes": 2097152,
  "max_log_bytes": 5242880,
  "servicos_criticos": ["wuauserv", "WinDefend", "Dnscache", "Dhcp", "EventLog", "RpcSs", "LanmanWorkstation", "Netlogon"],
  "certificate_thumbprint": null,
  "log_path": "C:\\ProgramData\\MrSupport\\logs\\agent.log",
  "token_path": "C:\\ProgramData\\MrSupport\\token.enc"
}
```

### Criptografia do token e limitação

O token individual é cifrado com `ConvertFrom-SecureString -Key`, usando uma chave AES de 32 bytes derivada por SHA-256 de `MachineGuid` (HKLM), nome do computador e um salt fixo do agente. Isso **não** é DPAPI com escopo de usuário/máquina puro: é uma chave local derivada de forma determinística.

**Limitação:** qualquer processo executado com privilégio de Administrador nesta máquina pode reconstruir a mesma chave e descriptografar `token.enc`. A ACL restrita reduz o risco para usuários comuns, mas não protege contra administradores locais comprometidos. Se houver suspeita de comprometimento, **revogue o agente no painel** (`POST /api/v1/admin/agentes/{id}/revogar`) e reinstale. Trocar a identidade da máquina (ex.: `MachineGuid`) também impede a descriptografia — nesse caso, faça novo enroll.

Nenhum token (`msi_` ou `msa_`) é gravado em log; o agente aplica máscara `***` em mensagens que contenham padrões de token.

## 5. Permissões

- `%ProgramData%\MrSupport` e `logs`: herança desativada, proprietário SYSTEM, apenas **SYSTEM** e **BUILTIN\Administrators** com controle total. Usuários comuns não leem config, token nem logs.
- Tarefa agendada: principal `SYSTEM`, `LogonType ServiceAccount`, `RunLevel Highest`.
- O agente roda em modo **somente leitura**; não precisa de permissão para escrever fora da própria pasta de logs.
- A coleta de eventos do Windows pode exigir privilégio administrativo; com SYSTEM ele está disponível.

## 6. Tarefa agendada

Nome: `MrSupport-Coleta`.

- Gatilho: repetição a cada `intervalo_coleta_segundos` (padrão 300 s / 5 min), começando 2 min após a instalação.
- `StartWhenAvailable` habilitado (executa assim que possível se o horário foi perdido).
- `RunOnlyIfNetworkAvailable = $true`: equivalente à opção "Executar somente quando uma rede estiver disponível" da interface; não é um parâmetro `-NetworkProfile` do `Register-ScheduledTask` no PowerShell 5.1.
- `MultipleInstances = IgnoreNew`, limite de execução de 10 minutos, `AllowStartIfOnBatteries` e `DontStopIfGoingOnBatteries`.

Comandos úteis:

```powershell
Get-ScheduledTask -TaskName MrSupport-Coleta | Select-Object TaskName,State
Get-ScheduledTaskInfo -TaskName MrSupport-Coleta | Select-Object LastRunTime,LastTaskResult,NextRunTime
Start-ScheduledTask -TaskName MrSupport-Coleta
```

`LastTaskResult = 0` indica sucesso; valores diferentes devem ser investigados no log.

## 7. Execução manual e diagnóstico

```powershell
# Diagnóstico local: coleta e valida tamanho, mas NÃO envia nada
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "C:\ProgramData\MrSupport\MrSupport-Agent.ps1" -Modo Diagnostico -VerboseLog

# Envio único imediato
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "C:\ProgramData\MrSupport\MrSupport-Agent.ps1" -Modo Ingest -VerboseLog
```

Modos: `Enroll` (exige `-InstallToken`), `Ingest` e `Diagnostico` (padrão). Erro no envio resulta em `exit 1`, adequado para a tarefa agendada.

## 8. Atualização

Com o novo `MrSupport-Agent.ps1` em mãos:

```powershell
.\Atualizar.ps1 -SourcePath "C:\Temp\mrsupport-agent\MrSupport-Agent.ps1"
```

O script: valida Administrador, guarda backup do script anterior como `MrSupport-Agent.ps1.bak`, copia a nova versão, verifica hash, preserva `config.json`/`token.enc`, confirma que o novo script carrega sem enviar dados e valida se a tarefa `MrSupport-Coleta` existe, aponta para o script correto e está restrita à rede. Use `-StartTask` para disparar uma coleta logo após a atualização. Se a tarefa estiver ausente, execute `Instalar.ps1` novamente (o enroll gerará novo token individual).

## 9. Remoção

```powershell
.\Desinstalar.ps1
# Digite SIM quando solicitado
# Em automação: .\Desinstalar.ps1 -Force
```

Remove a tarefa, o diretório `%ProgramData%\MrSupport` e todos os artefatos locais (config, token, logs, script). **Não remove dados já enviados ao servidor.** Para bloquear novas coletas, revogue o agente no painel antes ou depois da remoção. Por segurança, o script aborta se o caminho calculado não terminar em `MrSupport`.

## 10. Troubleshooting

| Sintoma | Causa provável | Ação |
|---|---|---|
| `Token de instalacao invalido, expirado ou revogado (401/403)` | `msi_` expirado, revogado ou usado duas vezes | Gerar novo token no painel. |
| `Falha ao descriptografar token individual` | `MachineGuid`/hostname mudou ou `token.enc` corrompido | Novo enroll (`Instalar.ps1` com novo `msi_`). |
| Erro TLS/certificado | Certificado autoassinado não confiável | Instalar CA localmente ou preencher `certificate_thumbprint` com a impressão digital do certificado. Nunca desativar validação. |
| HTTP 413 | Payload acima de 2 MB | O agente reduz eventos automaticamente e registra aviso em `dados_adicionais.observacoes`; se persistir, reduzir `max_eventos`/`max_processos` no config. |
| HTTP 429 / 5xx | Rate limit ou falha do servidor | O agente tenta até 3 vezes com backoff (2 s, 4 s, respeitando `Retry-After`). Verificar saúde da API. |
| `LastTaskResult != 0` | Falha na execução agendada | Ver `logs\agent.log`; testar `-Modo Diagnostico` e `-Modo Ingest` manualmente. |
| Sem eventos no payload | `Get-WinEvent` sem permissão ou filtro vazio | Confirmar execução como SYSTEM e eventos Critical/Error nas últimas 24 h. O log registra aviso. |
| Defender com campos nulos | Módulo `Get-MpComputerStatus` ausente | Verificar instalação do Defender; o agente não inventa valores e registra a origem no log. |

Para aumentar o detalhamento use `-VerboseLog`. Nenhuma mensagem de log conterá tokens.

## 11. O que é coletado / o que NÃO é coletado

**Coletado** (somente leitura, payload `schema_version: "1.0"`):

- `sistema`: hostname, serial, fabricante, modelo, SO, versão, build, arquitetura, domínio, usuário de execução, uptime e última inicialização.
- `cpu`: modelo, núcleos, threads e utilização.
- `memoria`: total, usada, livre e percentual.
- `discos_fisicos` e `volumes`: modelo/capacidade/estado/tipo de mídia; unidade, sistema de arquivos, espaço livre e percentual.
- `rede`: IP IPv4, MAC, DNS, gateway, DHCP e interfaces ativas.
- `processos`: até 10, ordenados por memória, com PID, memória e CPU.
- `servicos`: serviços com inicialização Automática e estado Parado. O campo `critico` é `true` **apenas** para a lista curta em `servicos_criticos`; os demais parados são `false`.
- `eventos`: Critical/Error de `System` e `Application` das últimas 24 h, no máximo 100, com mensagem truncada.
- `temporários`: contagem e bytes de `%TEMP%` e `C:\Windows\Temp` — **somente contagem, nada é apagado**.
- `defender`: `antivirus_enabled`, `real_time_enabled`, `assinaturas_atualizadas`, última atualização de assinaturas.
- `atualizacoes`: hotfixes recentes (título, data, KB).
- `dados_adicionais`: metadados da coleta e avisos de redução (sem dados pessoais).

**NÃO coletado / NÃO executado:**

- senhas, tokens de terceiros, cookies, credenciais ou chaves privadas;
- documentos pessoais, arquivos do usuário, conteúdo de e-mails ou histórico de navegação;
- conteúdo de arquivos temporários (apenas número e bytes agregados);
- comandos de correção, limpeza, exclusão de arquivos, parada/início de serviços, alterações de registry ou firewall;
- tokens em logs ou em query strings.

A identidade do computador segue o contrato: vínculo do `computador_id` no enroll → serial → hostname → criação de novo registro. Mudança de hardware com mesmo hostname atualiza o serial, sem duplicar o computador.

## 12. Payload de teste

O script `Test-Payload.ps1` gera um JSON sintético completo, marcado com `"schema_version":"1.0"` e `"dados_adicionais":{"teste":true,...}`, com hostname `PC-TESTE-MRSUPPORT` e endereços de documentação (`192.0.2.x`). **Ele não faz nenhuma requisição.**

```powershell
# Imprimir no console
.\Test-Payload.ps1

# Gravar em arquivo para validar o contrato/ingestão em ambiente de testes
.\Test-Payload.ps1 -OutputPath "C:\Temp\payload-teste-mrsupport.json"
```

Use somente em ambiente de homologação. Se enviar esse payload a um servidor real, ele criará/atualizará um computador de teste; portanto, **não o envie em produção**. Para validar a API sem efeito colateral, compare o JSON com o schema da seção `POST /agent/ingest` do `CONTRACT.md` e confira os cabeçalhos esperados (`X-MrSupport-Token` no ingest real, `X-MrSupport-Install-Token` no enroll).
