# Mr.Support Windows Diagnostic Agent — MVP 1.0

## Conteúdo
- `agent.ps1`: coleta passiva e envio de JSON.
- `install.ps1`: instala cópia em ProgramData e tarefa agendada como SYSTEM.
- `uninstall.ps1`: remove tarefa e arquivos.

## Instalação (PowerShell como Administrador)
```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\install.ps1 -ServerUrl 'https://SEU-SERVIDOR' -Token 'TOKEN-DO-AGENTE' -IntervalMinutes 5
```
O servidor precisa implementar `POST /api/agent/ingest` e aceitar `X-MrSupport-Token`.
Use HTTPS. Não exponha o endpoint na internet sem autenticação, rate limiting e validação.
Configuração fica em `C:\ProgramData\MrSupport\Agent\config.json`, ACL restrita a SYSTEM e Administradores.
Coletas ficam temporariamente em `spool`; falhas de envio deixam JSON para retentativa.

## Remoção
Execute `uninstall.ps1` como Administrador.

## Dados coletados
Inventário básico, Windows/build, hardware, RAM, volumes, IP/DNS/gateway, 10 processos de maior consumo de RAM, serviços automáticos parados, eventos críticos/erro dos últimos 24h (System e Application, até 100 por log), métricas de temporários, status Defender e 10 hotfixes recentes.

## Limitações e cautelas
- MVP de coleta; o servidor/API e painel ainda precisam ser desenvolvidos.
- Não é ferramenta de correção automática.
- Eventos podem incluir nomes, caminhos ou mensagens potencialmente sensíveis. Restrinja acesso e retenção.
- Use HTTPS e token distinto/rotacionável por ambiente ou cliente. Idealmente, evolua para autenticação por certificado ou identidade individual do agente.
- O parâmetro `interval_minutes` no config é informativo; a tarefa agendada define o intervalo durante instalação.
