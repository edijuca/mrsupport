# Execute this installer in an elevated PowerShell window.
param(
 [Parameter(Mandatory=$true)][string]$ServerUrl,
 [Parameter(Mandatory=$true)][string]$Token,
 [int]$IntervalMinutes=5
)
$ErrorActionPreference='Stop'
$Root=Join-Path $env:ProgramData 'MrSupport\Agent'
New-Item -ItemType Directory -Force -Path $Root | Out-Null
Copy-Item (Join-Path $PSScriptRoot 'agent.ps1') (Join-Path $Root 'agent.ps1') -Force
$config=@{server_url=$ServerUrl;token=$Token;interval_minutes=$IntervalMinutes}
$config | ConvertTo-Json | Set-Content (Join-Path $Root 'config.json') -Encoding UTF8
# Restrict access to SYSTEM and local Administrators (config holds the shared token).
icacls $Root /inheritance:r | Out-Null
icacls $Root /grant:r 'SYSTEM:(OI)(CI)F' 'Administrators:(OI)(CI)F' | Out-Null
$taskName='MrSupport Diagnostic Agent'
$action=New-ScheduledTaskAction -Execute 'PowerShell.exe' -Argument '-NoProfile -NonInteractive -ExecutionPolicy Bypass -File "C:\ProgramData\MrSupport\Agent\agent.ps1"'
$trigger=New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) -RepetitionInterval (New-TimeSpan -Minutes $IntervalMinutes) -RepetitionDuration (New-TimeSpan -Days 3650)
$principal=New-ScheduledTaskPrincipal -UserId 'SYSTEM' -RunLevel Highest
Register-ScheduledTask -TaskName $taskName -Action $action -Trigger $trigger -Principal $principal -Force | Out-Null
Start-ScheduledTask -TaskName $taskName
Write-Host 'Mr.Support Agent instalado. Consulte C:\ProgramData\MrSupport\Agent\agent.log'
