<#
.SYNOPSIS
Atualiza apenas o script do agente, preservando config.json e token.
Compativel com Windows PowerShell 5.1.
#>
param(
    [Parameter(Mandatory = $true)]
    [string] $SourcePath,
    [string] $ConfigPath,
    [string] $TaskName = 'MrSupport-Coleta',
    [switch] $StartTask
)

$ErrorActionPreference = 'Stop'
$atualDirPadrao = Join-Path $env:ProgramData 'MrSupport'
$atualConfigPath = if ($ConfigPath) { $ConfigPath } else { Join-Path $atualDirPadrao 'config.json' }
$atualDir = Split-Path -Parent $atualConfigPath
$atualDestino = Join-Path $atualDir 'MrSupport-Agent.ps1'

function Test-MrSupportAdmin {
    $identidade = [Security.Principal.WindowsIdentity]::GetCurrent()
    $principal = New-Object -TypeName Security.Principal.WindowsPrincipal -ArgumentList $identidade
    return $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}

if (-not (Test-MrSupportAdmin)) {
    throw 'Execute este script no contexto de Administrador.'
}
if (-not (Test-Path -LiteralPath $SourcePath -PathType Leaf)) { throw ("Script de origem nao encontrado: {0}" -f $SourcePath) }
if (-not (Test-Path -LiteralPath $atualConfigPath -PathType Leaf)) { throw ("Instalacao nao encontrada: {0}" -f $atualConfigPath) }
if (-not (Test-Path -LiteralPath $atualDestino -PathType Leaf)) { throw ("Script instalado nao encontrado: {0}" -f $atualDestino) }

$origemCompleta = (Resolve-Path -LiteralPath $SourcePath).Path
$destinoCompleto = (Resolve-Path -LiteralPath $atualDestino).Path
if ($origemCompleta -ieq $destinoCompleto) { throw 'Origem e destino sao o mesmo arquivo.' }

$hashAntes = (Get-FileHash -LiteralPath $atualDestino -Algorithm SHA256).Hash
$backup = $atualDestino + '.bak'
Copy-Item -LiteralPath $atualDestino -Destination $backup -Force
Copy-Item -LiteralPath $origemCompleta -Destination $atualDestino -Force
$hashDepois = (Get-FileHash -LiteralPath $atualDestino -Algorithm SHA256).Hash
$hashOrigem = (Get-FileHash -LiteralPath $origemCompleta -Algorithm SHA256).Hash
if ($hashDepois -ne $hashOrigem) {
    Copy-Item -LiteralPath $backup -Destination $atualDestino -Force
    throw 'Falha na copia; versao anterior restaurada.'
}

# Garante que o novo script e parseavel e que funcoes sao carregadas; nao envia nada.
. $atualDestino

$configAtual = Get-Content -LiteralPath $atualConfigPath -Raw -Encoding UTF8 | ConvertFrom-Json
$tokenExiste = Test-Path -LiteralPath ([string]$configAtual.token_path)
if (-not $configAtual -or -not $tokenExiste) {
    Write-Warning 'Config ou token nao localizado; verifique o arquivo de configuracao.'
}

$tarefa = Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
if (-not $tarefa) {
    Write-Warning ("Tarefa agendada '{0}' nao encontrada. Execute Instalar.ps1 novamente." -f $TaskName)
} else {
    $acaoValida = $false
    foreach ($acao in @($tarefa.Actions)) {
        if ($acao.Arguments -and $acao.Arguments.Contains($atualDestino)) { $acaoValida = $true }
    }
    $redeSomente = $true
    try { $redeSomente = [bool]$tarefa.Settings.RunOnlyIfNetworkAvailable } catch { $redeSomente = $false }
    if (-not $acaoValida) { Write-Warning 'A tarefa nao aponta para o script atualizado.' }
    if (-not $redeSomente) { Write-Warning 'A tarefa nao esta restrita a rede disponivel.' }
    Write-Host ("Tarefa {0}: estado={1}, acao_valida={2}, somente_com_rede={3}." -f $TaskName, $tarefa.State, $acaoValida, $redeSomente)
    if ($StartTask -and $acaoValida) {
        Start-ScheduledTask -TaskName $TaskName
        Write-Host 'Tarefa iniciada manualmente.'
    }
}

Write-Host ("Atualizacao concluida. Backup: {0}. Config e token preservados." -f $backup)
