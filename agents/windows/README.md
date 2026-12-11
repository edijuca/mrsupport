# Agente Windows — Mr.Support

Pasta com os scripts do agente Windows (compatíveis com **Windows PowerShell 5.1**).

| Arquivo | Função |
|---|---|
| `MrSupport-Agent.ps1` | Coleta somente leitura e envio para `/api/v1/agent/enroll` e `/api/v1/agent/ingest`. |
| `Instalar.ps1` | Enroll, token criptografado, ACL restrita e tarefa agendada `MrSupport-Coleta` (SYSTEM, 5 min, somente com rede). |
| `Atualizar.ps1` | Substitui o script preservando `config.json` e token; valida a tarefa. |
| `Desinstalar.ps1` | Remove tarefa e arquivos locais (com confirmação); não apaga dados do servidor. |
| `Test-Payload.ps1` | Gera payload sintético de teste, **sem enviar** ao servidor. |

## Uso rápido

```powershell
# Como Administrador, na pasta do agente:
.\Instalar.ps1 -ServerUrl "https://servidor:8443"

# Coleta manual (sem envio):
powershell.exe -NoProfile -File "C:\ProgramData\MrSupport\MrSupport-Agent.ps1" -Modo Diagnostico -VerboseLog

# Payload sintético para validar a API (sem envio):
.\Test-Payload.ps1 | Out-File -Encoding utf8 payload-teste.json
```

Documentação completa: `docs/AGENTE_WINDOWS.md` na raiz do projeto.

**Segurança:** o agente não executa correções, não apaga arquivos, não altera registry/serviços e não coleta senhas, documentos pessoais, histórico de navegação ou e-mails. Tokens nunca são gravados em texto puro nem em logs.
