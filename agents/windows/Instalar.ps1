<#
.SYNOPSIS
Instala o agente Mr.Support com enroll, token criptografado e tarefa agendada.
Compativel com Windows PowerShell 5.1. Exige Executar como Administrador.
#>
param(
    [string] $ServerUrl,
    [string] $ConfigPath,
    [string] $ClienteId,
    [int] $IntervaloSegundos = 300,
    [object] $InstallToken,
    [switch] $VerboseLog
)

$ErrorActionPreference = 'Stop'
$installTaskName = 'MrSupport-Coleta'
$installDirPadrao = Join-Path $env:ProgramData 'MrSupport'
$installConfigPath = if ($ConfigPath) { $ConfigPath } else { Join-Path $installDirPadrao 'config.json' }
$installServerUrl = $ServerUrl
$installToken = $InstallToken
$installVerbose = [bool]$VerboseLog

function Test-MrSupportAdmin {
    $identidade = [Security.Principal.WindowsIdentity]::GetCurrent()
    $principal = New-Object -TypeName Security.Principal.WindowsPrincipal -ArgumentList $identidade
    return $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}

function Set-MrSupportAclRestrita {
    param([string] $Path)
    $sidSystem = New-Object -TypeName System.Security.Principal.SecurityIdentifier -ArgumentList 'S-1-5-18'
    $sidAdmins = New-Object -TypeName System.Security.Principal.SecurityIdentifier -ArgumentList 'S-1-5-32-544'
    $acl = Get-Acl -LiteralPath $Path
    $acl.SetAccessRuleProtection($true, $false)
    foreach ($regra in @($acl.Access)) { $acl.RemoveAccessRule($regra) | Out-Null }
    $heranca = [Security.AccessControl.InheritanceFlags]::ContainerInherit -bor [Security.AccessControl.InheritanceFlags]::ObjectInherit
    foreach ($sid in @($sidSystem, $sidAdmins)) {
        $regra = New-Object -TypeName System.Security.AccessControl.FileSystemAccessRule -ArgumentList @(
            $sid,
            [Security.AccessControl.FileSystemRights]::FullControl,
            $heranca,
            [Security.AccessControl.PropagationFlags]::None,
            [Security.AccessControl.AccessControlType]::Allow
        )
        $acl.AddAccessRule($regra)
    }
    $acl.SetOwner($sidSystem)
    Set-Acl -LiteralPath $Path -AclObject $acl
}

function Write-MrSupportJsonArquivo {
    param([string] $Path, [object] $Objeto)
    $json = $Objeto | ConvertTo-Json -Depth 8
    [IO.File]::WriteAllText($Path, $json, (New-Object -TypeName System.Text.UTF8Encoding -ArgumentList $false))
}

if (-not (Test-MrSupportAdmin)) {
    throw 'Execute este script no contexto de Administrador (Executar como Administrador).'
}

if (-not $installServerUrl) {
    $installServerUrl = Read-Host 'URL base do servidor (ex.: https://servidor:8443 ou .../api/v1)'
}
if ([string]::IsNullOrWhiteSpace($installServerUrl)) { throw 'URL do servidor obrigatoria.' }
if ($IntervaloSegundos -lt 60) { throw 'Intervalo minimo: 60 segundos (padrao 300).' }

$installDir = Split-Path -Parent $installConfigPath
$installLogsDir = Join-Path $installDir 'logs'
foreach ($dir in @($installDir, $installLogsDir)) {
    if (-not (Test-Path -LiteralPath $dir)) { New-Item -ItemType Directory -Path $dir -Force | Out-Null }
}
Set-MrSupportAclRestrita -Path $installDir
Set-MrSupportAclRestrita -Path $installLogsDir

if (-not (Test-Path -LiteralPath $installConfigPath)) {
    $configNovo = [ordered]@{
        server_url                = $installServerUrl.Trim().TrimEnd('/')
        cliente_id                = $(if ($ClienteId) { $ClienteId } else { $null })
        intervalo_coleta_segundos = $IntervaloSegundos
        timeout_segundos          = 30
        max_tentativas            = 3
        max_processos             = 10
        max_eventos               = 100
        max_payload_bytes         = 2097152
        max_log_bytes             = 5242880
        servicos_criticos         = @('wuauserv', 'WinDefend', 'Dnscache', 'Dhcp', 'EventLog', 'RpcSs', 'LanmanWorkstation', 'Netlogon')
        certificate_thumbprint    = $null
        log_path                  = (Join-Path $installLogsDir 'agent.log')
        token_path                = (Join-Path $installDir 'token.enc')
    }
    Write-MrSupportJsonArquivo -Path $installConfigPath -Objeto $configNovo
    Write-Host ("Config criada: {0}" -f $installConfigPath)
} else {
    Write-Host ("Config existente preservada: {0}" -f $installConfigPath)
    $configAtual = Get-Content -LiteralPath $installConfigPath -Raw -Encoding UTF8 | ConvertFrom-Json
    $alterou = $false
    if ($configAtual.PSObject.Properties.Name -contains 'server_url' -and $configAtual.server_url -ne $installServerUrl.Trim().TrimEnd('/')) {
        $configAtual.server_url = $installServerUrl.Trim().TrimEnd('/')
        $alterou = $true
        Write-Host 'server_url atualizado no config existente.'
    }
    $valoresPadrao = @{
        token_path        = (Join-Path $installDir 'token.enc')
        log_path          = (Join-Path $installLogsDir 'agent.log')
        timeout_segundos  = 30
        max_tentativas    = 3
        max_processos     = 10
        max_eventos       = 100
        max_payload_bytes = 2097152
        max_log_bytes     = 5242880
    }
    foreach ($chave in $valoresPadrao.Keys) {
        if ($configAtual.PSObject.Properties.Name -notcontains $chave) {
            $configAtual | Add-Member -NotePropertyName $chave -NotePropertyValue $valoresPadrao[$chave]
            $alterou = $true
        }
    }
    if ($alterou) { Write-MrSupportJsonArquivo -Path $installConfigPath -Objeto $configAtual }
}

$scriptOrigem = Join-Path $PSScriptRoot 'MrSupport-Agent.ps1'
if (-not (Test-Path -LiteralPath $scriptOrigem)) { throw ("Script do agente nao encontrado: {0}" -f $scriptOrigem) }
$scriptDestino = Join-Path $installDir 'MrSupport-Agent.ps1'
Copy-Item -LiteralPath $scriptOrigem -Destination $scriptDestino -Force

# Dot-source: funcoes ficam disponiveis no mesmo processo; o token nunca aparece na linha de comando.
. $scriptOrigem
$script:MrSupportVerbose = $installVerbose

if ($null -ne $installToken) {
    if ($installToken -is [SecureString]) { $installSecureToken = $installToken }
    else { $installSecureToken = ConvertTo-SecureString -String ([string]$installToken) -AsPlainText -Force }
} else {
    $installSecureToken = Read-Host -AsSecureString 'Token de instalacao (msi_..., copiado do painel; exibido uma unica vez)'
}

$resultadoEnroll = Invoke-MrSupportEnroll -InstallToken $installSecureToken -ConfigPath $installConfigPath -ServerUrl $installServerUrl -VerboseLog:$installVerbose
$configAposEnroll = Get-Content -LiteralPath $installConfigPath -Raw -Encoding UTF8 | ConvertFrom-Json
$intervaloEfetivo = 300
if ($configAposEnroll.PSObject.Properties.Name -contains 'intervalo_coleta_segundos' -and [int]$configAposEnroll.intervalo_coleta_segundos -gt 0) {
    $intervaloEfetivo = [int]$configAposEnroll.intervalo_coleta_segundos
}

$powershellExe = Join-Path $PSHOME 'powershell.exe'
if (-not (Test-Path -LiteralPath $powershellExe)) { $powershellExe = 'powershell.exe' }
$argumentos = '-NoProfile -NonInteractive -WindowStyle Hidden -ExecutionPolicy Bypass -File "{0}" -Modo Ingest -ConfigPath "{1}"' -f $scriptDestino, $installConfigPath
$acao = New-ScheduledTaskAction -Execute $powershellExe -Argument $argumentos -WorkingDirectory $installDir
$gatilho = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(2) -RepetitionInterval (New-TimeSpan -Seconds $intervaloEfetivo) -RepetitionDuration (New-TimeSpan -Days 3650)
$configuracao = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Minutes 10) -MultipleInstances IgnoreNew
try {
    $configuracao.RunOnlyIfNetworkAvailable = $true
} catch {
    throw 'Nao foi possivel configurar execucao somente com rede disponivel na tarefa agendada.'
}
$principal = New-ScheduledTaskPrincipal -UserId 'SYSTEM' -LogonType ServiceAccount -RunLevel Highest

Register-ScheduledTask -TaskName $installTaskName -Action $acao -Trigger $gatilho -Settings $configuracao -Principal $principal -Description 'Mr.Support - coleta somente leitura e envio de telemetria.' -Force | Out-Null

$tarefa = Get-ScheduledTask -TaskName $installTaskName -ErrorAction Stop
Write-Host ("Instalacao concluida. Tarefa: {0} (estado {1}), intervalo {2}s, computador_id {3}." -f $installTaskName, $tarefa.State, $intervaloEfetivo, $resultadoEnroll.ComputadorId)
Write-Host 'Token individual armazenado criptografado. Nao sera exibido novamente.'
