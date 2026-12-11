# Inventário de computadores — agente + painel web

Coleta, sem digitar comandos manualmente:

| Informação | Origem no Windows |
|---|---|
| Info geral | `systeminfo` |
| Info detalhada | `msinfo32 /report` |
| BIOS | `Win32_BIOS` (CIM/PowerShell) |
| RAM | `Win32_PhysicalMemory` (CIM/PowerShell) |
| Discos | `Get-PhysicalDisk` (com fallback para `Win32_DiskDrive`) |
| Bateria | `powercfg /batteryreport` |
| Licença | `slmgr /dli` (via `cscript`, para sair em texto) |
| Temporários | 12 categorias com varredura e limpeza pelo painel |
| **Falhas do Windows** | **Event Viewer, BSOD, Minidumps, Confiabilidade, Memória** |

Arquitetura:

```
   PC A  ─┐
   PC B  ─┼── HTTP (POST /api/reportar) ──>  SERVIDOR CENTRAL  <── navegador
   PC C  ─┘        GET /api/tarefas            (painel web)
```

O agente guarda a última coleta em `agente_cache.json`. O painel responde
instantaneamente com esse cache; o botão **Atualizar** solicita uma nova coleta
e o agente a executa no próximo ciclo (intervalo padrão: 30 s). O mesmo vale
para a varredura e a limpeza de temporários.

Tudo em **Python padrão** — sem `pip install`. Python 3.8+.

---

## 1. Servidor central

Pode rodar em Windows, Linux ou macOS. Apenas precisa ser alcançável pela rede.

```bash
python servidor.py --port 8000 --token TROQUE_ESTE_SEGREDO
```

Para proteger o botão **Limpar selecionados** com uma senha:

```bash
python servidor.py --port 8000 --token TROQUE_ESTE_SEGREDO --senha-limpeza OUTRA_SENHA
```

A senha também pode vir da variável de ambiente `INVENTARIO_SENHA_LIMPEZA`.

Abra `http://<ip-do-servidor>:8000/`. Os dados ficam em `servidor_state.json`
e sobrevivem a reinícios.

Se estiver no Windows, libere a porta no firewall:

```bat
netsh advfirewall firewall add rule name="Painel Inventario" dir=in action=allow protocol=TCP localport=8000
```

> O token precisa ser o **mesmo** no servidor e em todos os agentes.
> Mantenha `limpeza_temp.py` na mesma pasta de `servidor.py` para que o painel
> use exatamente os mesmos IDs de categoria do agente (sem isso, ele usa uma
> lista fixa de fallback).

## 2. Agentes (um por computador Windows)

Copie **`agente.py`, `limpeza_temp.py` e `falhas_windows.py`** para cada PC, na mesma pasta.
Edite `iniciar_agente.bat` e ajuste:

```bat
set INVENTARIO_URL=http://192.168.1.10:8000
set INVENTARIO_TOKEN=TROQUE_ESTE_SEGREDO
```

Teste antes de agendar:

```bat
testar_agente.bat
```

Se aparecer `{'ok': True, ...}`, instale o agente como tarefa agendada
(executa na inicialização, em segundo plano, sem janela e com privilégio de
Administrador — necessário para limpar pastas de sistema):

```bat
instalar_agente.bat
```

Para usar sem .bat, direto no terminal **elevado**:

```bat
python agente.py --once
python agente.py --servidor http://192.168.1.10:8000 --token TROQUE_ESTE_SEGREDO
```

Opções do agente:

| Opção | Significado |
|---|---|
| `--servidor URL` | URL do servidor central |
| `--token TOKEN` | Token compartilhado |
| `--intervalo N` | Segundos entre verificações (padrão 30) |
| `--once` | Coleta, envia e encerra (ideal para teste) |

Também dá para configurar por variáveis de ambiente: `INVENTARIO_URL`,
`INVENTARIO_TOKEN`, `INVENTARIO_INTERVALO`.

## 3. Uso diário

- **`/`** — lista de computadores: OS, RAM, IP, usuário, status online/offline,
  idade da última coleta, botões **Atualizar** e **Temporários**.
- **`/host/<id>`** — detalhes completos: BIOS, cada pente de memória, cada disco,
  bateria, licença e seções do MSInfo32 (texto bruto em `<details>`).
- **`/limpeza/<id>`** — estado dos temporários, seleção de categorias,
  botões **Atualizar tamanhos** e **Limpar selecionados**, e resultado da
  última execução.
- Atualização automática das páginas de inventário a cada 20 s. A página de
  limpeza não recarrega sozinha, para não perder a seleção nem a mensagem.
- API JSON: `/api/hosts`, `/api/host/<id>`, `/api/tarefas/<id>`,
  `/api/reportar`, `/api/atualizar/<id>`, `/api/limpeza/escanear/<id>`,
  `/api/limpeza/limpar/<id>`.

## 4. Limpeza de temporários

As 12 categorias implementadas em `limpeza_temp.py`:

| ID | Conteúdo | Risco |
|---|---|---|
| `temp` | `%TEMP%`, Temp do Windows, LocalCache/TempState da Store e Xbox | baixo |
| `update` | Download/DataStore/DeliveryOptimization do Windows Update, USOPrivate/USOShared | médio |
| `explorer` | INetCache, WebCache, History, ConnectedDevicesPlatform, ícones, miniaturas, itens recentes | médio |
| `crashes` | WER, Diagnosis, CrashDumps, LiveKernelReports | baixo |
| `browser` | Cache/Code Cache/GPUCache/ShaderCache/Service Worker (Chrome, Edge, Brave) e cache2 (Firefox) | baixo |
| `shader` | NVIDIA GLCache/DXCache, AMD DxCache, D3DSCache, DirectX, Steam htmlcache | baixo |
| `syslogs` | WinSxS PendingDeletes/Renames, Search, CBS, DISM, Panther, TeamViewer/AnyDesk | médio |
| `oemlogs` | Logs Dell, HP, Lenovo, ASUS, Acer, CCM e ccmsetup | baixo |
| `prefetch` | `%windir%\Prefetch` | médio |
| `network` | `ipconfig /flushdns` + `netsh winsock reset` | alto |
| `recyclebin` | Esvazia a Lixeira | alto |
| `fontcache` | Cache de fontes do Windows | baixo |

- Por padrão vêm marcadas apenas as categorias de risco baixo/médio usuais.
  **`network` e `recyclebin` nunca vêm marcadas** e aparecem em vermelho.
- **Atualizar tamanhos** solicita uma nova varredura; **Limpar selecionados**
  fila a limpeza para o próximo ciclo do agente. O resultado aparece em
  **Última limpeza**, com antes/depois por categoria.
- Espaço liberado é medido antes/depois. Categorias que só executam comandos
  (como `network`) mostram `0 B`, pois não há arquivos para medir.
- Serviços e o Explorer são parados apenas se estavam rodando, e restaurados
  ao final. Erros em cada categoria são registrados na mensagem.
- `netsh winsock reset` pode exigir reinício do Windows. Esvaziar a Lixeira é
  irreversível.
- É necessário executar o agente como Administrador (o `instalar_agente.bat`
  já registra a tarefa com `/rl HIGHEST`).

As categorias foram **reimplementadas em Python padrão** a partir do
comportamento documentado do RyTuneX (AGPL-3.0); nenhum código C# foi copiado.

Para testar o módulo isoladamente no próprio PC Windows:

```bat
python limpeza_temp.py --scan
python limpeza_temp.py --limpar temp --dry-run
python testar_limpeza.py
```

## 5. Diagnóstico de Falhas do Windows (v1.1+)

O módulo `falhas_windows.py` coleta automaticamente:

| Fonte | O que coleta |
|---|---|
| **Event Viewer (System log)** | Eventos críticos das últimas 72h: Kernel-Power (41, 68), Disco (11, 58, 129, 153, 157), Bugcheck (1001), Serviços (7000, 7001, 7023, 7024, 7031, 7034), Gráfico/TDR (383), PnP (219), etc. |
| **BSOD / Bugchecks** | Evento 1001 com códigos de parada (ex: `0x000000D1`, `0x00000133`) e nomes amigáveis (`DRIVER_IRQL_NOT_LESS_OR_EQUAL`, `DPC_WATCHDOG_VIOLATION`). |
| **Minidumps / Memory.dmp** | Lista arquivos em `%windir%\Minidump`, `MEMORY.DMP`, `LiveKernelReports` com tamanho e data. |
| **Monitor de Confiabilidade (RAC)** | Últimos 100 registros: falhas de aplicativo, falhas de hardware, atualizações, instalações. |
| **Diagnóstico de Memória** | Status da tarefa agendada `RunFullMemoryDiagnostic` e último resultado do `mdsched`. |

No painel web, acesse **`/host/<id>`** → seção **"Falhas do Windows — Eventos/BSOD/Memory"**.

Para testar isoladamente no Windows:

```bat
python falhas_windows.py --json
python falhas_windows.py --eventos 168   # última semana
```

---

## 6. Observações importantes

- `powercfg /batteryreport` em desktops sem bateria não gera arquivo; o painel
  mostra a mensagem do Windows em vez de um erro.
- `msinfo32 /report` e `systeminfo` demoram de alguns segundos a ~1 minuto.
  Por isso a coleta é cacheada e só repetida quando alguém clica em **Atualizar**.
- `slmgr /dli` normalmente abre uma janela; o agente usa `cscript //Nologo
  slmgr.vbs /dli` para capturar o texto.
- O servidor não tem login: mantenha-o em rede confiável, troque o token
  padrão e use `--senha-limpeza` se quiser uma proteção extra no botão. Para
  expor fora da LAN, coloque atrás de um proxy com autenticação.
- O ID do agente é derivado do nome do computador + domínio, então é estável
  entre coletas e reinícios.
