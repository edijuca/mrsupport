# Mr.Support Windows Diagnostic Agent
# PowerShell 5.1+ | Read-only collection | JSON telemetry
$ErrorActionPreference = 'Continue'
$Root = Join-Path $env:ProgramData 'MrSupport\Agent'
$ConfigPath = Join-Path $Root 'config.json'
$LogPath = Join-Path $Root 'agent.log'
$Spool = Join-Path $Root 'spool'
New-Item -ItemType Directory -Force -Path $Root,$Spool | Out-Null

function Log($msg) {
    "$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') $msg" | Add-Content -Path $LogPath -Encoding UTF8
}
function Safe($script) { try { & $script } catch { $null } }
if (!(Test-Path $ConfigPath)) { Log "Config ausente; encerrando."; exit 2 }
$config = Get-Content $ConfigPath -Raw | ConvertFrom-Json
$server = [string]$config.server_url
$token = [string]$config.token
$interval = [int]$config.interval_minutes
if (!$server) { Log "server_url nao configurado."; exit 2 }

$os = Get-CimInstance Win32_OperatingSystem
$cs = Get-CimInstance Win32_ComputerSystem
$cpu = Get-CimInstance Win32_Processor | Select-Object -First 1
$uptime = (Get-Date) - $os.LastBootUpTime
$memTotal = [double]$cs.TotalPhysicalMemory
$memFree = [double]$os.FreePhysicalMemory * 1KB
$disks = @(Get-CimInstance Win32_LogicalDisk -Filter "DriveType=3" | ForEach-Object {
    [pscustomobject]@{drive=$_.DeviceID; volume=$_.VolumeName; filesystem=$_.FileSystem;
      total_bytes=$_.Size; free_bytes=$_.FreeSpace;
      free_percent=if($_.Size){[math]::Round($_.FreeSpace/$_.Size*100,2)}else{$null}}
})
$net = @(Get-CimInstance Win32_NetworkAdapterConfiguration | Where-Object IPEnabled | ForEach-Object {
    [pscustomobject]@{description=$_.Description; mac=$_.MACAddress; ipv4=@($_.IPAddress | Where-Object {$_ -match '^\d{1,3}(\.\d{1,3}){3}$'});
      gateway=@($_.DefaultIPGateway); dns=@($_.DNSServerSearchOrder); dhcp=$_.DHCPEnabled}
})
$events = @()
foreach($logName in 'System','Application') {
  try {
    $events += @(Get-WinEvent -FilterHashtable @{LogName=$logName;Level=1,2;StartTime=(Get-Date).AddDays(-1)} -MaxEvents 100 |
      ForEach-Object { [pscustomobject]@{log=$_.LogName; time=$_.TimeCreated.ToString('o'); provider=$_.ProviderName; id=$_.Id; level=$_.LevelDisplayName; message=($_.Message -replace '\s+',' ').Substring(0,[math]::Min(500,($_.Message -replace '\s+',' ').Length)) } })
  } catch {}
}
$topProcesses = @(Get-Process | Sort-Object WorkingSet64 -Descending | Select-Object -First 10 |
  ForEach-Object { [pscustomobject]@{name=$_.Name; pid=$_.Id; memory_mb=[math]::Round($_.WorkingSet64/1MB,1); cpu_seconds=$_.CPU} })
$services = @(Get-CimInstance Win32_Service | Where-Object {$_.State -ne 'Running' -and $_.StartMode -eq 'Auto'} |
  Select-Object -First 100 | ForEach-Object { [pscustomobject]@{name=$_.Name; display_name=$_.DisplayName; state=$_.State; start_mode=$_.StartMode} })
$tempStats = @()
foreach($p in @($env:TEMP, "$env:WINDIR\Temp")) {
 try { if(Test-Path $p) { $files=Get-ChildItem $p -File -Recurse -Force -ErrorAction SilentlyContinue;
   $tempStats += [pscustomobject]@{path=$p; file_count=@($files).Count; total_mb=[math]::Round((($files|Measure-Object Length -Sum).Sum)/1MB,1)} } } catch {}
}
$defender=Safe { Get-MpComputerStatus | Select-Object AntivirusEnabled,RealTimeProtectionEnabled,AntivirusSignatureLastUpdated }
$hotfix=Safe { Get-HotFix | Sort-Object InstalledOn -Descending | Select-Object -First 10 HotFixID,InstalledOn,Description }
$payload=[pscustomobject]@{
  agent_version='1.0.0'; collected_at=(Get-Date).ToString('o'); hostname=$env:COMPUTERNAME;
  user_context=$env:USERNAME; serial_number=(Safe { (Get-CimInstance Win32_BIOS).SerialNumber });
  manufacturer=$cs.Manufacturer; model=$cs.Model; domain=$cs.Domain; windows=$os.Caption;
  version=$os.Version; build=$os.BuildNumber; architecture=$os.OSArchitecture;
  last_boot=$os.LastBootUpTime.ToString('o'); uptime_hours=[math]::Round($uptime.TotalHours,2);
  cpu_name=$cpu.Name; cpu_cores=$cpu.NumberOfCores; cpu_threads=$cpu.NumberOfLogicalProcessors;
  cpu_load_percent=$cpu.LoadPercentage; ram_total_bytes=$memTotal; ram_free_bytes=$memFree;
  ram_used_percent=if($memTotal){[math]::Round((1-$memFree/$memTotal)*100,2)}else{$null};
  disks=$disks; network=$net; top_processes=$topProcesses; stopped_auto_services=$services;
  critical_errors_last_24h=$events; temp_directories=$tempStats; defender=$defender; recent_hotfixes=$hotfix
}
$json=$payload | ConvertTo-Json -Depth 8
$filename=Join-Path $Spool ("{0}_{1}.json" -f $env:COMPUTERNAME,(Get-Date -Format 'yyyyMMddHHmmss'))
$json | Set-Content -Path $filename -Encoding UTF8
try {
  $headers=@{'X-MrSupport-Token'=$token}
  Invoke-RestMethod -Uri ($server.TrimEnd('/')+'/api/agent/ingest') -Method Post -Headers $headers -ContentType 'application/json' -Body ([System.Text.Encoding]::UTF8.GetBytes($json)) -TimeoutSec 20 | Out-Null
  Remove-Item $filename -Force
  Log "Coleta enviada com sucesso."
} catch { Log ("Falha no envio: "+$_.Exception.Message) }
# Retry queued reports, up to 20
Get-ChildItem $Spool -Filter '*.json' | Select-Object -First 20 | ForEach-Object {
 try {
  $queued=Get-Content $_.FullName -Raw
  Invoke-RestMethod -Uri ($server.TrimEnd('/')+'/api/agent/ingest') -Method Post -Headers @{'X-MrSupport-Token'=$token} -ContentType 'application/json' -Body ([System.Text.Encoding]::UTF8.GetBytes($queued)) -TimeoutSec 20 | Out-Null
  Remove-Item $_.FullName -Force
 } catch {}
}
Log "Execucao concluida."
