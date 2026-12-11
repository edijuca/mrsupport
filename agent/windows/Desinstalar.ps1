<#
.SYNOPSIS
Remove a instalacao local do agente Mr.Support. Nao remove dados no servidor.
Compativel com Windows PowerShell 5.1.
#>
param(
    [string] $ConfigPath,
    [string] $TaskName = 'MrSupport-Coleta',
    [switch] $Force
)

$ErrorActionPreference = 'Stop'
$desinstDirPadrao = Join-Path $env:ProgramData 'MrSupport'
$desinstConfigPath = if ($ConfigPath) { $ConfigPath } else { Join-Path $desinstDirPadrao 'config.json' }
$desinstDir = Split-Path -Parent $desinstConfigPath

function Test-MrSupportAdmin {
    $identidade = [Security.Principal.WindowsIdentity]::GetCurrent()
    $principal = New-Object -TypeName Security.Principal.WindowsPrincipal -ArgumentList $identidade
    return $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}

if (-not (Test-MrSupportAdmin)) {
    throw 'Execute este script no contexto de Administrador.'
}
if ((Split-Path -Leaf $desinstDir) -ne 'MrSupport') {
    throw ("Caminho de instalacao inesperado: {0}. Abortando por seguranca." -f $desinstDir)
}
if (-not $Force) {
    $resposta = Read-Host ("Confirma a REMOCAO LOCAL do agente, incluindo config, token e logs em {0}? Digite SIM para continuar" -f $desinstDir)
    if ($resposta -ne 'SIM') {
        Write-Host 'Cancelado. Nada foi removido.'
        exit 0
    }
}

$tarefa = Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
if ($tarefa) {
    if ($tarefa.State -ne 'Ready') { Stop-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue }
    Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false
    Write-Host ("Tarefa removida: {0}" -f $TaskName)
} else {
    Write-Host ("Tarefa nao encontrada: {0}" -f $TaskName)
}

if (Test-Path -LiteralPath $desinstDir) {
    Remove-Item -LiteralPath $desinstDir -Recurse -Force
    Write-Host ("Diretorio local removido: {0}" -f $desinstDir)
} else {
    Write-Host ("Diretorio local nao encontrado: {0}" -f $desinstDir)
}

Write-Host 'Os dados ja enviados ao servidor NAO foram removidos. Revogue o agente no painel se desejar bloquear novas coletas.'
