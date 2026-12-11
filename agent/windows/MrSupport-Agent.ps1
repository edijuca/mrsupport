<#
.SYNOPSIS
Agente Windows do Mr.Support - coleta somente leitura e envio para /api/v1/agent/*.

.DESCRIPTION
Compatível com Windows PowerShell 5.1. Nao executa correcoes, nao apaga arquivos,
nao altera servicos/registry e nao coleta credenciais ou dados pessoais.
Nunca imprime tokens: todos os logs passam por mascara.
#>
param(
    [string] $ServerUrl,
    [string] $ConfigPath = (Join-Path $env:ProgramData 'MrSupport\config.json'),
    [ValidateSet('Enroll', 'Ingest', 'Diagnostico')]
    [string] $Modo = 'Diagnostico',
    [object] $InstallToken,
    [switch] $VerboseLog
)

$ErrorActionPreference = 'Stop'
$script:MrSupportVersao = '1.0.0'
$script:MrSupportVerbose = [bool]$VerboseLog

$script:MrSupportPadroes = @{
    server_url                 = $null
    cliente_id                 = $null
    intervalo_coleta_segundos  = 300
    timeout_segundos           = 30
    max_tentativas             = 3
    max_processos              = 10
    max_eventos                = 100
    max_payload_bytes          = 2097152
    max_log_bytes              = 5242880
    servicos_criticos          = @('wuauserv', 'WinDefend', 'Dnscache', 'Dhcp', 'EventLog', 'RpcSs', 'LanmanWorkstation', 'Netlogon')
    certificate_thumbprint     = $null
    log_path                   = (Join-Path $env:ProgramData 'MrSupport\logs\agent.log')
    token_path                 = (Join-Path $env:ProgramData 'MrSupport\token.enc')
}

function Get-MrSupportConfigValue {
    param([object] $Config, [string] $Name, [object] $Default)
    if ($null -eq $Config) { return $Default }
    $prop = $Config.PSObject.Properties[$Name]
    if ($null -ne $prop -and $null -ne $prop.Value) { return $prop.Value }
    return $Default
}

function Get-MrSupportConfig {
    param([string] $Path)
    $config = $null
    if ($Path -and (Test-Path -LiteralPath $Path)) {
        try {
            $config = Get-Content -LiteralPath $Path -Raw -Encoding UTF8 | ConvertFrom-Json
        } catch {
            # Nao loga conteudo de config (pode conter dados sensiveis).
            Write-MrSupportLog -Level 'WARN' -Message 'config.json invalido; usando valores padrao.' -Config $null
            $config = $null
        }
    }

    $p = $script:MrSupportPadroes
    $servicos = @(Get-MrSupportConfigValue -Config $config -Name 'servicos_criticos' -Default $p.servicos_criticos)
    $timeout = [int](Get-MrSupportConfigValue -Config $config -Name 'timeout_segundos' -Default $p.timeout_segundos)
    $tentativas = [int](Get-MrSupportConfigValue -Config $config -Name 'max_tentativas' -Default $p.max_tentativas)

    return [pscustomobject]@{
        ServerUrl              = [string](Get-MrSupportConfigValue -Config $config -Name 'server_url' -Default $p.server_url)
        ClienteId              = Get-MrSupportConfigValue -Config $config -Name 'cliente_id' -Default $null
        Intervalo              = [int](Get-MrSupportConfigValue -Config $config -Name 'intervalo_coleta_segundos' -Default $p.intervalo_coleta_segundos)
        TimeoutSegundos        = $(if ($timeout -gt 0) { $timeout } else { 30 })
        MaxTentativas          = $(if ($tentativas -gt 0 -and $tentativas -le 3) { $tentativas } else { 3 })
        MaxProcessos           = $([math]::Min(10, [math]::Max(1, [int](Get-MrSupportConfigValue -Config $config -Name 'max_processos' -Default $p.max_processos))))
        MaxEventos             = $([math]::Min(100, [math]::Max(1, [int](Get-MrSupportConfigValue -Config $config -Name 'max_eventos' -Default $p.max_eventos))))
        MaxPayloadBytes        = $([math]::Max(1024, [math]::Min(2097152, [int64](Get-MrSupportConfigValue -Config $config -Name 'max_payload_bytes' -Default $p.max_payload_bytes))))
        MaxLogBytes            = [int64](Get-MrSupportConfigValue -Config $config -Name 'max_log_bytes' -Default $p.max_log_bytes)
        ServicosCriticos       = $servicos
        CertificateThumbprint  = [string](Get-MrSupportConfigValue -Config $config -Name 'certificate_thumbprint' -Default $p.certificate_thumbprint)
        LogPath                = [string](Get-MrSupportConfigValue -Config $config -Name 'log_path' -Default $p.log_path)
        TokenPath              = [string](Get-MrSupportConfigValue -Config $config -Name 'token_path' -Default $p.token_path)
        Raw                    = $config
    }
}

function ConvertTo-MrSupportLogSeguro {
    param([string] $Message)
    if ($null -eq $Message) { return '' }
    $safe = $Message -replace '(?i)(X-MrSupport-(?:Install-)?Token\s*[:=]\s*)([^\s,;""]+)', '$1***'
    $safe = $safe -replace '\b(ms[ai]_[A-Za-z0-9_-]{6,})\b', '***'
    return $safe
}

function Write-MrSupportLog {
    param([string] $Level, [string] $Message, [object] $Config)
    $safe = ConvertTo-MrSupportLogSeguro -Message $Message
    $linha = '{0} [{1}] {2}' -f (Get-Date).ToString('o'), $Level, $safe
    try {
        $path = if ($Config) { $Config.LogPath } else { (Join-Path $env:ProgramData 'MrSupport\logs\agent.log') }
        if (-not $path) { $path = Join-Path $env:ProgramData 'MrSupport\logs\agent.log' }
        $dir = Split-Path -Parent $path
        if (-not (Test-Path -LiteralPath $dir)) { New-Item -ItemType Directory -Path $dir -Force | Out-Null }
        $limite = if ($Config -and $Config.MaxLogBytes -gt 0) { [int64]$Config.MaxLogBytes } else { 5242880 }
        if ((Test-Path -LiteralPath $path) -and ((Get-Item -LiteralPath $path).Length -ge $limite)) {
            $rot2 = "$path.2"
            $rot1 = "$path.1"
            if (Test-Path -LiteralPath $rot2) { Remove-Item -LiteralPath $rot2 -Force }
            if (Test-Path -LiteralPath $rot1) { Move-Item -LiteralPath $rot1 -Destination $rot2 -Force }
            Move-Item -LiteralPath $path -Destination $rot1 -Force
        }
        Add-Content -LiteralPath $path -Value $linha -Encoding UTF8
    } catch {
        # Nao aborta a coleta por falha de log.
    }
    if ($script:MrSupportVerbose) { Write-Host $linha }
}

function Get-MrSupportApiBase {
    param([string] $Url)
    if ([string]::IsNullOrWhiteSpace($Url)) { throw 'server_url nao configurado.' }
    $base = $Url.Trim().TrimEnd('/')
    if ($base -notmatch '/api/v1$') { $base = $base + '/api/v1' }
    return $base
}

function Set-MrSupportTls {
    param([object] $Config)
    try {
        $protocol = [Net.SecurityProtocolType]::Tls12
        try { $protocol = $protocol -bor ([Net.SecurityProtocolType]3072) } catch { }
        [Net.ServicePointManager]::SecurityProtocol = $protocol
    } catch {
        Write-MrSupportLog -Level 'WARN' -Message 'Nao foi possivel forcar TLS 1.2 explicitamente.' -Config $Config
    }

    # Fixacao opcional de certificado autoassinado. Nunca desativa a validacao.
    $thumb = if ($Config) { [string]$Config.CertificateThumbprint } else { '' }
    if (-not [string]::IsNullOrWhiteSpace($thumb)) {
        try {
            $callback = [Net.Security.RemoteCertificateValidationCallback] {
                param($sender, $certificate, $chain, $sslPolicyErrors)
                if ($null -eq $certificate) { return $false }
                return ([string]$certificate.Thumbprint -ieq $script:MrSupportCertThumb)
            }
            $script:MrSupportCertThumb = $thumb
            [Net.ServicePointManager]::ServerCertificateValidationCallback = $callback
        } catch {
            Write-MrSupportLog -Level 'WARN' -Message 'Falha ao configurar fixacao de certificado; validacao padrao mantida.' -Config $Config
        }
    }
}

function Get-MrSupportMachineKey {
    $seed = ''
    try {
        $guid = (Get-ItemProperty -LiteralPath 'HKLM:\SOFTWARE\Microsoft\Cryptography' -Name 'MachineGuid' -ErrorAction Stop).MachineGuid
        $seed = [string]$guid
    } catch {
        try { $seed = [string](Get-CimInstance -ClassName Win32_ComputerSystemProduct -ErrorAction Stop).UUID } catch { $seed = '' }
    }
    $material = $seed + '|' + $env:COMPUTERNAME + '|MrSupport-Agent-v1'
    $sha = [Security.Cryptography.SHA256]::Create()
    try { return $sha.ComputeHash([Text.Encoding]::UTF8.GetBytes($material)) } finally { $sha.Dispose() }
}

function Save-MrSupportToken {
    param([SecureString] $SecureToken, [object] $Config)
    $encrypted = ConvertFrom-SecureString -SecureString $SecureToken -Key (Get-MrSupportMachineKey)
    $path = $Config.TokenPath
    $dir = Split-Path -Parent $path
    if (-not (Test-Path -LiteralPath $dir)) { New-Item -ItemType Directory -Path $dir -Force | Out-Null }
    [IO.File]::WriteAllText($path, $encrypted, (New-Object -TypeName System.Text.UTF8Encoding -ArgumentList $false))
}

function Read-MrSupportToken {
    param([object] $Config)
    $path = $Config.TokenPath
    if (-not $path -or -not (Test-Path -LiteralPath $path)) { return $null }
    try {
        $encrypted = [IO.File]::ReadAllText($path)
        $secure = ConvertTo-SecureString -String $encrypted -Key (Get-MrSupportMachineKey)
        $ptr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
        try { return [Runtime.InteropServices.Marshal]::PtrToStringUni($ptr) }
        finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($ptr) }
    } catch {
        Write-MrSupportLog -Level 'ERROR' -Message 'Falha ao descriptografar token individual (criptografia ligada a maquina).' -Config $Config
        return $null
    }
}

function ConvertTo-MrSupportPlainText {
    param([object] $Value)
    if ($null -eq $Value) { return $null }
    if ($Value -is [SecureString]) {
        $ptr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($Value)
        try { return [Runtime.InteropServices.Marshal]::PtrToStringUni($ptr) }
        finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($ptr) }
    }
    return [string]$Value
}

function Set-MrSupportConfigValor {
    param([string] $Path, [string] $Nome, [object] $Valor)
    if (-not (Test-Path -LiteralPath $Path)) { return }
    $obj = Get-Content -LiteralPath $Path -Raw -Encoding UTF8 | ConvertFrom-Json
    if ($obj.PSObject.Properties.Name -contains $Nome) { $obj.$Nome = $Valor }
    else { $obj | Add-Member -NotePropertyName $Nome -NotePropertyValue $Valor }
    $json = $obj | ConvertTo-Json -Depth 8
    [IO.File]::WriteAllText($Path, $json, (New-Object -TypeName System.Text.UTF8Encoding -ArgumentList $false))
}

function ConvertTo-MrSupportIsoUtc {
    param([object] $Data)
    if ($null -eq $Data) { return $null }
    try {
        $d = [datetime]$Data
        if ($d.Kind -eq [DateTimeKind]::Unspecified) { $d = [datetime]::SpecifyKind($d, [DateTimeKind]::Local) }
        if ($d.Kind -eq [DateTimeKind]::Local) { $d = $d.ToUniversalTime() }
        return $d.ToString('yyyy-MM-ddTHH:mm:ssZ', [Globalization.CultureInfo]::InvariantCulture)
    } catch { return $null }
}

function Get-MrSupportTexto {
    param([object] $Valor, [int] $TamanhoMaximo = 1000)
    if ($null -eq $Valor) { return $null }
    $texto = [string]$Valor
    if ($texto.Length -gt $TamanhoMaximo) { return $texto.Substring(0, $TamanhoMaximo) + ' ... [truncado]' }
    return $texto
}

function Get-MrSupportSistema {
    $cs = Get-CimInstance -ClassName Win32_ComputerSystem -ErrorAction Stop
    $bios = Get-CimInstance -ClassName Win32_BIOS -ErrorAction SilentlyContinue
    $os = Get-CimInstance -ClassName Win32_OperatingSystem -ErrorAction Stop
    $uptime = [int64][math]::Max(0, ((Get-Date) - $os.LastBootUpTime).TotalSeconds)
    $usuario = [Security.Principal.WindowsIdentity]::GetCurrent().Name

    return [ordered]@{
        hostname            = [string]$cs.Name
        nome_amigavel       = $null
        fabricante          = Get-MrSupportTexto -Valor $cs.Manufacturer -TamanhoMaximo 200
        modelo              = Get-MrSupportTexto -Valor $cs.Model -TamanhoMaximo 200
        serial              = Get-MrSupportTexto -Valor $bios.SerialNumber -TamanhoMaximo 200
        sistema_operacional = Get-MrSupportTexto -Valor $os.Caption -TamanhoMaximo 200
        versao              = [string]$os.Version
        build               = [string]$os.BuildNumber
        arquitetura         = [string]$os.OSArchitecture
        dominio             = [string]$cs.Domain
        usuario_execucao    = [string]$usuario
        uptime_segundos     = $uptime
        ultima_inicializacao = ConvertTo-MrSupportIsoUtc -Data $os.LastBootUpTime
    }
}

function Get-MrSupportCpu {
    $modelo = ''
    $nucleos = 0
    $threads = 0
    $info = Get-CimInstance -ClassName Win32_Processor -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($info) {
        $modelo = Get-MrSupportTexto -Valor $info.Name -TamanhoMaximo 200
        $nucleos = [int]$info.NumberOfCores
        $threads = [int]$info.NumberOfLogicalProcessors
    }

    $utilizacao = 0.0
    try {
        $amostra = Get-Counter -Counter '\Processor(_Total)\% Processor Time' -SampleInterval 1 -MaxSamples 1 -ErrorAction Stop
        if ($amostra.CounterSamples.Count -gt 0) { $utilizacao = [double]$amostra.CounterSamples[0].CookedValue }
    } catch {
        try {
            $perf = Get-CimInstance -ClassName Win32_PerfFormattedData_PerfOS_Processor -Filter "Name='_Total'" -ErrorAction Stop
            if ($perf) { $utilizacao = [double]$perf.PercentProcessorTime }
        } catch { }
    }

    return [ordered]@{
        modelo              = $modelo
        nucleos             = $nucleos
        threads             = $threads
        utilizacao_percent  = [math]::Round([math]::Max(0, [math]::Min(100, $utilizacao)), 1)
    }
}

function Get-MrSupportMemoria {
    $os = Get-CimInstance -ClassName Win32_OperatingSystem -ErrorAction Stop
    $totalKb = [double]$os.TotalVisibleMemorySize
    $livreKb = [double]$os.FreePhysicalMemory
    $utilizadaKb = [math]::Max(0, $totalKb - $livreKb)
    $percentual = if ($totalKb -gt 0) { [math]::Round(($utilizadaKb / $totalKb) * 100, 1) } else { 0.0 }
    return [ordered]@{
        total_bytes         = [int64]($totalKb * 1024)
        utilizada_bytes     = [int64]($utilizadaKb * 1024)
        livre_bytes         = [int64]($livreKb * 1024)
        percentual_utilizada = $percentual
    }
}

function Get-MrSupportDiscosFisicos {
    $itens = @()
    foreach ($disco in @(Get-CimInstance -ClassName Win32_DiskDrive -ErrorAction SilentlyContinue)) {
        $media = [string]$disco.MediaType
        $modelo = Get-MrSupportTexto -Valor $disco.Model -TamanhoMaximo 200
        if ("$modelo $media" -match 'SSD') { $tipo = 'SSD' }
        elseif ($media -match 'Removable') { $tipo = 'Removivel' }
        elseif ($media -match 'Fixed') { $tipo = 'HDD' }
        else { $tipo = if ($media) { $media } else { 'Desconhecido' } }
        $itens += [ordered]@{
            modelo            = $modelo
            capacidade_bytes  = [int64]$disco.Size
            status_saude      = [string]$disco.Status
            midia_tipo        = Get-MrSupportTexto -Valor $tipo -TamanhoMaximo 50
        }
    }
    return @($itens)
}

function Get-MrSupportVolumes {
    $itens = @()
    foreach ($v in @(Get-CimInstance -ClassName Win32_LogicalDisk -Filter 'DriveType=3' -ErrorAction SilentlyContinue)) {
        $capacidade = [double]$v.Size
        $livre = [double]$v.FreeSpace
        $percentual = if ($capacidade -gt 0) { [math]::Round(($livre / $capacidade) * 100, 1) } else { 0.0 }
        $itens += [ordered]@{
            unidade            = [string]$v.DeviceID
            nome_volume        = Get-MrSupportTexto -Valor $v.VolumeName -TamanhoMaximo 200
            sistema_arquivos   = [string]$v.FileSystem
            capacidade_bytes   = [int64]$capacidade
            espaco_livre_bytes = [int64]$livre
            percentual_livre   = $percentual
        }
    }
    return @($itens)
}

function Get-MrSupportRede {
    $ipv4Pattern = '^\d{1,3}(\.\d{1,3}){3}$'
    $configs = @(Get-CimInstance -ClassName Win32_NetworkAdapterConfiguration -ErrorAction SilentlyContinue | Where-Object { $_.IPEnabled -eq $true -and $_.IPAddress })
    $principal = $configs | Select-Object -First 1
    $ip = ''
    $mac = ''
    $gateway = ''
    $dns = @()
    $dhcp = $false
    if ($principal) {
        $ip = @($principal.IPAddress | Where-Object { $_ -match $ipv4Pattern }) | Select-Object -First 1
        $mac = [string]$principal.MACAddress
        $gateway = @($principal.DefaultIPGateway | Where-Object { $_ -match $ipv4Pattern }) | Select-Object -First 1
        $dns = @($principal.DNSServerSearchOrder)
        $dhcp = [bool]$principal.DHCPEnabled
    }

    $interfaces = @()
    foreach ($nic in @(Get-CimInstance -ClassName Win32_NetworkAdapter -ErrorAction SilentlyContinue | Where-Object { $_.NetConnectionStatus -eq 2 -or $_.NetEnabled -eq $true })) {
        $velocidade = 0
        if ($nic.Speed) { $velocidade = [int64]([double]$nic.Speed / 1048576) }
        $interfaces += [ordered]@{
            nome           = Get-MrSupportTexto -Valor $nic.NetConnectionID -TamanhoMaximo 200
            status         = if ($nic.NetConnectionStatus -eq 2) { 'Up' } else { 'Disconnected' }
            velocidade_mbps = $velocidade
        }
    }

    return [ordered]@{
        ip         = [string]$ip
        mac        = [string]$mac
        dns        = @($dns)
        gateway    = [string]$gateway
        dhcp       = $dhcp
        interfaces = @($interfaces)
    }
}

function Get-MrSupportProcessos {
    param([int] $Maximo)
    $cpuInfo = Get-CimInstance -ClassName Win32_Processor -ErrorAction SilentlyContinue | Select-Object -First 1
    $cores = 1
    if ($cpuInfo -and [int]$cpuInfo.NumberOfLogicalProcessors -gt 0) { $cores = [int]$cpuInfo.NumberOfLogicalProcessors }

    $inicio = @{}
    foreach ($p in @(Get-Process -ErrorAction SilentlyContinue)) {
        try { $inicio[[int]$p.Id] = [double]$p.CPU } catch { }
    }
    $relogio = [Diagnostics.Stopwatch]::StartNew()
    Start-Sleep -Milliseconds 1000
    $decorrido = [math]::Max(0.1, $relogio.Elapsed.TotalSeconds)
    $relogio.Stop()

    $itens = @()
    $processos = @(Get-Process -ErrorAction SilentlyContinue | Sort-Object WorkingSet64 -Descending | Select-Object -First $Maximo)
    foreach ($p in $processos) {
        $delta = 0.0
        $pidAtual = [int]$p.Id
        if ($inicio.ContainsKey($pidAtual)) { $delta = [math]::Max(0, [double]$p.CPU - $inicio[$pidAtual]) }
        $percentual = ($delta / ($decorrido * $cores)) * 100
        $nome = [string]$p.ProcessName
        if ($nome -and -not $nome.EndsWith('.exe', [StringComparison]::OrdinalIgnoreCase)) { $nome = $nome + '.exe' }
        $itens += [ordered]@{
            nome          = Get-MrSupportTexto -Valor $nome -TamanhoMaximo 200
            pid           = $pidAtual
            memoria_bytes = [int64]$p.WorkingSet64
            cpu_percent   = [math]::Round([math]::Min(100, $percentual), 1)
        }
    }
    return @($itens)
}

function Get-MrSupportServicos {
    param([object] $Config)
    $criticos = @($Config.ServicosCriticos)
    $itens = @()
    $parados = @(Get-CimInstance -ClassName Win32_Service -ErrorAction SilentlyContinue | Where-Object { $_.StartMode -eq 'Auto' -and $_.State -ne 'Running' } | Sort-Object Name)
    $ordenados = @(@($parados | Where-Object { $criticos -contains $_.Name }) + @($parados | Where-Object { $criticos -notcontains $_.Name }))
    foreach ($s in $ordenados) {
        $itens += [ordered]@{
            nome               = [string]$s.Name
            nome_amigavel      = Get-MrSupportTexto -Valor $s.DisplayName -TamanhoMaximo 200
            estado             = [string]$s.State
            tipo_inicializacao = [string]$s.StartMode
            critico            = [bool]($criticos -contains $s.Name)
        }
    }
    return @($itens)
}

function Get-MrSupportEventos {
    param([int] $Maximo, [object] $Config)
    $inicio = (Get-Date).AddHours(-24)
    $coletados = @()
    foreach ($log in @('System', 'Application')) {
        try {
            $parametros = @{ LogName = $log; Level = @(1, 2); StartTime = $inicio }
            $coletados += @(Get-WinEvent -FilterHashtable $parametros -MaxEvents $Maximo -ErrorAction Stop)
        } catch {
            Write-MrSupportLog -Level 'WARN' -Message ("Nao foi possivel ler eventos do log {0}." -f $log) -Config $Config
        }
    }
    $itens = @()
    foreach ($e in @($coletados | Sort-Object TimeCreated -Descending | Select-Object -First $Maximo)) {
        $nivel = if ([int]$e.Level -eq 1) { 'critical' } else { 'error' }
        $itens += [ordered]@{
            log              = [string]$e.LogName
            origem           = Get-MrSupportTexto -Valor $e.ProviderName -TamanhoMaximo 200
            event_id         = [int]$e.Id
            nivel            = $nivel
            mensagem         = Get-MrSupportTexto -Valor $e.Message -TamanhoMaximo 1000
            event_record_id  = [int64]$e.RecordId
            timestamp        = ConvertTo-MrSupportIsoUtc -Data $e.TimeCreated
        }
    }
    return @($itens)
}

function Get-MrSupportTemporarios {
    $caminhos = @()
    foreach ($p in @($env:TEMP, (Join-Path $env:windir 'Temp'))) {
        if ($p -and -not ($caminhos -contains $p)) { $caminhos += $p }
    }
    $itens = @()
    foreach ($caminho in $caminhos) {
        $quantidade = 0
        $bytes = [int64]0
        try {
            $stats = Get-ChildItem -LiteralPath $caminho -File -Recurse -Force -ErrorAction SilentlyContinue | Measure-Object -Property Length -Sum
            $quantidade = [int]$stats.Count
            if ($stats.Sum) { $bytes = [int64]$stats.Sum }
        } catch { }
        $itens += [ordered]@{
            caminho            = Get-MrSupportTexto -Valor $caminho -TamanhoMaximo 500
            quantidade_arquivos = $quantidade
            bytes              = $bytes
        }
    }
    return @($itens)
}

function Get-MrSupportDefender {
    param([object] $Config)
    $ativado = $null
    $tempoReal = $null
    $assinaturaEm = $null
    $origem = 'Get-MpComputerStatus'
    try {
        if (Get-Command -Name 'Get-MpComputerStatus' -ErrorAction SilentlyContinue) {
            $status = Get-MpComputerStatus -ErrorAction SilentlyContinue
            if ($status) {
                $ativado = [bool]$status.AntivirusEnabled
                $tempoReal = [bool]$status.RealTimeProtectionEnabled
                $assinaturaEm = $status.AntivirusSignatureLastUpdated
            }
        } else { $origem = 'indisponivel' }
    } catch { $origem = 'indisponivel' }

    if ($null -eq $ativado) {
        try {
            $av = @(Get-CimInstance -Namespace 'root\SecurityCenter2' -ClassName AntiVirusProduct -ErrorAction SilentlyContinue)
            if ($av.Count -gt 0) { $ativado = $true; $origem = 'SecurityCenter2 (tempo real indisponivel)' }
        } catch { }
    }

    $atualizadas = $null
    if ($assinaturaEm) {
        try { $atualizadas = ((Get-Date) - [datetime]$assinaturaEm).TotalDays -le 7 }
        catch { $atualizadas = $null }
    }

    if ($origem -ne 'Get-MpComputerStatus') {
        Write-MrSupportLog -Level 'WARN' -Message ('Status detalhado do Defender indisponivel; origem: {0}.' -f $origem) -Config $Config
    }

    return [ordered]@{
        antivirus_enabled             = $ativado
        real_time_enabled             = $tempoReal
        assinaturas_atualizadas       = $atualizadas
        ultima_atualizacao_assinaturas = ConvertTo-MrSupportIsoUtc -Data $assinaturaEm
    }
}

function Get-MrSupportAtualizacoes {
    $itens = @()
    foreach ($h in @(Get-HotFix -ErrorAction SilentlyContinue | Where-Object { $_.InstalledOn } | Sort-Object InstalledOn -Descending | Select-Object -First 20)) {
        $titulo = if ($h.Description) { [string]$h.Description } else { [string]$h.HotFixID }
        $itens += [ordered]@{
            titulo       = Get-MrSupportTexto -Valor $titulo -TamanhoMaximo 300
            instalada_em = ConvertTo-MrSupportIsoUtc -Data $h.InstalledOn
            kb           = Get-MrSupportTexto -Valor $h.HotFixID -TamanhoMaximo 50
        }
    }
    return @($itens)
}

function New-MrSupportPayload {
    param([object] $Config)
    $eventos = @(Get-MrSupportEventos -Maximo ([int]$Config.MaxEventos) -Config $Config)

    $payload = [ordered]@{
        schema_version = '1.0'
        coletado_em    = (Get-Date).ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ssZ', [Globalization.CultureInfo]::InvariantCulture)
        agente         = [ordered]@{ versao = $script:MrSupportVersao; hostname = [string]$env:COMPUTERNAME }
        sistema        = Get-MrSupportSistema
        cpu            = Get-MrSupportCpu
        memoria        = Get-MrSupportMemoria
        discos_fisicos = @(Get-MrSupportDiscosFisicos)
        volumes        = @(Get-MrSupportVolumes)
        rede           = Get-MrSupportRede
        processos      = @(Get-MrSupportProcessos -Maximo ([int]$Config.MaxProcessos))
        servicos       = @(Get-MrSupportServicos -Config $Config)
        eventos        = $eventos
        temporarios    = @(Get-MrSupportTemporarios)
        defender       = Get-MrSupportDefender -Config $Config
        atualizacoes   = @(Get-MrSupportAtualizacoes)
        dados_adicionais = [ordered]@{
            teste                 = $false
            observacoes           = @()
            eventos_coletados     = $eventos.Count
            limite_eventos        = [int]$Config.MaxEventos
            limite_processos      = [int]$Config.MaxProcessos
        }
    }
    return $payload
}

function ConvertTo-MrSupportJson {
    param([System.Collections.IDictionary] $Payload, [int64] $MaxBytes, [object] $Config)
    $json = ConvertTo-Json -InputObject $Payload -Depth 12 -Compress
    $bytes = [Text.Encoding]::UTF8.GetByteCount($json)
    $rodada = 0

    while ($bytes -gt $MaxBytes -and $rodada -lt 12) {
        $rodada++
        $reduziu = $false
        $observacoes = @($Payload['dados_adicionais']['observacoes'])

        if (@($Payload['eventos']).Count -gt 0) {
            $novo = [int][math]::Floor(@($Payload['eventos']).Count / 2)
            $Payload['eventos'] = @($Payload['eventos'] | Select-Object -First $novo)
            $observacoes += 'Eventos reduzidos para respeitar o limite de payload.'
            $reduziu = $true
        } elseif (@($Payload['processos']).Count -gt 3) {
            $Payload['processos'] = @($Payload['processos'] | Select-Object -First 3)
            $observacoes += 'Processos reduzidos para respeitar o limite de payload.'
            $reduziu = $true
        } elseif (@($Payload['servicos']).Count -gt 0) {
            $novo = [int][math]::Floor(@($Payload['servicos']).Count / 2)
            $Payload['servicos'] = @($Payload['servicos'] | Select-Object -First $novo)
            $observacoes += 'Servicos reduzidos para respeitar o limite de payload.'
            $reduziu = $true
        } elseif (@($Payload['atualizacoes']).Count -gt 0) {
            $novo = [int][math]::Floor(@($Payload['atualizacoes']).Count / 2)
            $Payload['atualizacoes'] = @($Payload['atualizacoes'] | Select-Object -First $novo)
            $observacoes += 'Atualizacoes reduzidas para respeitar o limite de payload.'
            $reduziu = $true
        } elseif (@($Payload['temporarios']).Count -gt 1) {
            $Payload['temporarios'] = @($Payload['temporarios'] | Select-Object -First 1)
            $observacoes += 'Temporarios reduzidos para respeitar o limite de payload.'
            $reduziu = $true
        } else {
            foreach ($e in @($Payload['eventos'])) {
                if ($e['mensagem'] -and [string]$e['mensagem'] -match '.{201,}') {
                    $e['mensagem'] = ([string]$e['mensagem']).Substring(0, 200) + ' ... [truncado]'
                    $reduziu = $true
                }
            }
            if (-not $reduziu) {
                foreach ($e in @($Payload['eventos'])) { $e['mensagem'] = '' }
                if (@($Payload['eventos']).Count -gt 0) {
                    $observacoes += 'Mensagens de eventos removidas para respeitar o limite de payload.'
                    $reduziu = $true
                }
            }
        }

        $Payload['dados_adicionais']['observacoes'] = $observacoes
        if (-not $reduziu) { break }
        $json = ConvertTo-Json -InputObject $Payload -Depth 12 -Compress
        $bytes = [Text.Encoding]::UTF8.GetByteCount($json)
    }

    if ($bytes -gt $MaxBytes) { throw 'Payload acima do limite mesmo apos reducao.' }
    if ($rodada -gt 0) { Write-MrSupportLog -Level 'WARN' -Message ('Payload reduzido em {0} rodada(s); tamanho final {1} bytes.' -f $rodada, $bytes) -Config $Config }
    return $json
}

function Invoke-MrSupportRequest {
    param(
        [string] $Url,
        [hashtable] $Headers,
        [string] $BodyJson,
        [object] $Config,
        [int] $MaxAttempts = 0
    )
    $tentativas = if ($MaxAttempts -gt 0) { $MaxAttempts } else { [int]$Config.MaxTentativas }
    if ($tentativas -lt 1) { $tentativas = 1 }
    if ($tentativas -gt 3) { $tentativas = 3 }
    $bodyBytes = [Text.Encoding]::UTF8.GetBytes($BodyJson)
    $status = 0

    for ($i = 1; $i -le $tentativas; $i++) {
        try {
            $resposta = Invoke-RestMethod -Uri $Url -Method Post -Headers $Headers -ContentType 'application/json; charset=utf-8' -Body $bodyBytes -TimeoutSec ([int]$Config.TimeoutSegundos) -ErrorAction Stop
            return [pscustomobject]@{ OK = $true; Response = $resposta; Reason = 'ok'; Status = 200 }
        } catch {
            $ex = $_
            $status = 0
            if ($ex.Exception.Response) {
                try { $status = [int]$ex.Exception.Response.StatusCode } catch { }
            }
            $tentarDeNovo = $false
            $motivo = 'erro'
            switch ($status) {
                401 { $motivo = 'autorizacao'; $tentarDeNovo = $false }
                403 { $motivo = 'autorizacao'; $tentarDeNovo = $false }
                413 { $motivo = 'payload'; $tentarDeNovo = $false }
                429 { $motivo = 'limite'; $tentarDeNovo = $true }
                default {
                    if ($status -eq 0 -or $status -ge 500) { $motivo = 'servidor'; $tentarDeNovo = $true }
                    else { $motivo = 'requisicao'; $tentarDeNovo = $false }
                }
            }
            Write-MrSupportLog -Level 'WARN' -Message ('Falha na requisicao {0}: status={1}, tentativa={2}/{3}, motivo={4}.' -f $Url, $status, $i, $tentativas, $motivo) -Config $Config
            if (-not $tentarDeNovo) { return [pscustomobject]@{ OK = $false; Response = $null; Reason = $motivo; Status = $status } }
            if ($i -lt $tentativas) {
                $espera = [math]::Min(30, [math]::Pow(2, $i))
                try {
                    $retryAfter = $ex.Exception.Response.Headers['Retry-After']
                    $segundos = 0
                    if ($retryAfter -and [int]::TryParse([string]$retryAfter, [ref]$segundos) -and $segundos -gt 0) { $espera = [math]::Min(30, $segundos) }
                } catch { }
                Start-Sleep -Seconds $espera
            }
        }
    }
    return [pscustomobject]@{ OK = $false; Response = $null; Reason = 'esgotado'; Status = $status }
}

function Invoke-MrSupportEnroll {
    param(
        [object] $InstallToken,
        [string] $ConfigPath,
        [string] $ServerUrl,
        [switch] $VerboseLog
    )
    if ($VerboseLog) { $script:MrSupportVerbose = $true }
    $cfg = Get-MrSupportConfig -Path $ConfigPath
    if ($ServerUrl) { $cfg.ServerUrl = $ServerUrl }
    Set-MrSupportTls -Config $cfg

    $tokenInstalacao = ConvertTo-MrSupportPlainText -Value $InstallToken
    if ([string]::IsNullOrWhiteSpace($tokenInstalacao)) { throw 'Token de instalacao ausente.' }

    $sistema = Get-MrSupportSistema
    $corpo = [ordered]@{
        sistema = [ordered]@{
            hostname            = $sistema.hostname
            serial              = $sistema.serial
            fabricante          = $sistema.fabricante
            modelo              = $sistema.modelo
            sistema_operacional = $sistema.sistema_operacional
            versao              = $sistema.versao
            build               = $sistema.build
            arquitetura         = $sistema.arquitetura
            dominio             = $sistema.dominio
        }
        agente = [ordered]@{ versao = $script:MrSupportVersao }
    }
    $json = ConvertTo-Json -InputObject $corpo -Depth 8 -Compress
    $base = Get-MrSupportApiBase -Url $cfg.ServerUrl
    $resultado = Invoke-MrSupportRequest -Url ($base + '/agent/enroll') -Headers @{ 'X-MrSupport-Install-Token' = $tokenInstalacao } -BodyJson $json -Config $cfg

    if (-not $resultado.OK) {
        $msg = if ($resultado.Reason -eq 'autorizacao') { 'Token de instalacao invalido, expirado ou revogado (401/403).' }
               elseif ($resultado.Reason -eq 'payload') { 'Servidor rejeitou o corpo do enroll (413).' }
               else { ('Falha no enroll: {0} (HTTP {1}).' -f $resultado.Reason, $resultado.Status) }
        Write-MrSupportLog -Level 'ERROR' -Message $msg -Config $cfg
        throw $msg
    }

    $tokenIndividual = [string]$resultado.Response.token
    if (-not $tokenIndividual.StartsWith('msa_')) {
        throw 'Resposta de enroll sem token individual valido.'
    }
    $seguro = ConvertTo-SecureString -String $tokenIndividual -AsPlainText -Force
    Save-MrSupportToken -SecureToken $seguro -Config $cfg

    $intervalo = [int]$resultado.Response.intervalo_coleta_segundos
    if ($intervalo -gt 0 -and $ConfigPath -and (Test-Path -LiteralPath $ConfigPath)) {
        Set-MrSupportConfigValor -Path $ConfigPath -Nome 'intervalo_coleta_segundos' -Valor $intervalo
    }

    Write-MrSupportLog -Level 'INFO' -Message ('Enroll concluido; token individual armazenado criptografado (***), computador_id={0}, intervalo={1}s.' -f $resultado.Response.computador_id, $intervalo) -Config $cfg
    return [pscustomobject]@{
        ComputadorId = [int]$resultado.Response.computador_id
        Intervalo    = $intervalo
    }
}

function Invoke-MrSupportIngest {
    param(
        [string] $ConfigPath,
        [string] $ServerUrl,
        [switch] $VerboseLog
    )
    if ($VerboseLog) { $script:MrSupportVerbose = $true }
    $cfg = Get-MrSupportConfig -Path $ConfigPath
    if ($ServerUrl) { $cfg.ServerUrl = $ServerUrl }
    Set-MrSupportTls -Config $cfg

    $token = Read-MrSupportToken -Config $cfg
    if (-not $token) {
        Write-MrSupportLog -Level 'ERROR' -Message 'Token individual ausente ou ilegivel; execute o enroll novamente.' -Config $cfg
        return $false
    }

    $payload = New-MrSupportPayload -Config $cfg
    try { $json = ConvertTo-MrSupportJson -Payload $payload -MaxBytes $cfg.MaxPayloadBytes -Config $cfg }
    catch {
        Write-MrSupportLog -Level 'ERROR' -Message 'Nao foi possivel gerar payload dentro do limite.' -Config $cfg
        return $false
    }

    $base = Get-MrSupportApiBase -Url $cfg.ServerUrl
    $headers = @{ 'X-MrSupport-Token' = $token }
    $resultado = Invoke-MrSupportRequest -Url ($base + '/agent/ingest') -Headers $headers -BodyJson $json -Config $cfg

    if (-not $resultado.OK -and $resultado.Reason -eq 'payload') {
        $payload['eventos'] = @()
        $obs = @($payload['dados_adicionais']['observacoes']) + 'Eventos removidos apos HTTP 413.'
        $payload['dados_adicionais']['observacoes'] = $obs
        try { $json = ConvertTo-MrSupportJson -Payload $payload -MaxBytes $cfg.MaxPayloadBytes -Config $cfg } catch { $json = $null }
        if ($json) { $resultado = Invoke-MrSupportRequest -Url ($base + '/agent/ingest') -Headers $headers -BodyJson $json -Config $cfg -MaxAttempts 1 }
    }

    if ($resultado.OK) {
        Write-MrSupportLog -Level 'INFO' -Message ('Coleta enviada: coleta_id={0}, alertas_criados={1}, eventos_novos={2}.' -f $resultado.Response.coleta_id, $resultado.Response.alertas_criados, $resultado.Response.eventos_novos) -Config $cfg
        return $true
    }
    Write-MrSupportLog -Level 'ERROR' -Message ('Falha no ingest: {0} (HTTP {1}).' -f $resultado.Reason, $resultado.Status) -Config $cfg
    return $false
}

function Invoke-MrSupportDiagnostico {
    param(
        [string] $ConfigPath,
        [string] $ServerUrl,
        [switch] $VerboseLog
    )
    if ($VerboseLog) { $script:MrSupportVerbose = $true }
    $cfg = Get-MrSupportConfig -Path $ConfigPath
    if ($ServerUrl) { $cfg.ServerUrl = $ServerUrl }
    Set-MrSupportTls -Config $cfg
    $payload = New-MrSupportPayload -Config $cfg
    $json = ConvertTo-MrSupportJson -Payload $payload -MaxBytes $cfg.MaxPayloadBytes -Config $cfg
    $bytes = [Text.Encoding]::UTF8.GetByteCount($json)
    $tokenPresente = Test-Path -LiteralPath $cfg.TokenPath
    Write-Host 'Mr.Support - diagnostico local (nenhum dado foi enviado)'
    Write-Host ('  hostname: {0}' -f $payload['sistema']['hostname'])
    Write-Host ('  schema_version: {0}' -f $payload['schema_version'])
    Write-Host ('  processos: {0} | eventos: {1} | servicos parados: {2}' -f @($payload['processos']).Count, @($payload['eventos']).Count, @($payload['servicos']).Count)
    Write-Host ('  payload: {0} bytes (limite {1})' -f $bytes, $cfg.MaxPayloadBytes)
    Write-Host ('  token individual local: {0}' -f $(if ($tokenPresente) { 'presente (mascarado)' } else { 'ausente' }))
    Write-MrSupportLog -Level 'INFO' -Message ('Diagnostico local concluido; {0} bytes; nada enviado.' -f $bytes) -Config $cfg
    return $true
}

function Invoke-MrSupportAgentMain {
    $cfg = Get-MrSupportConfig -Path $ConfigPath
    try {
        switch ($Modo) {
            'Enroll' {
                if (-not $InstallToken) { throw 'Enroll exige -InstallToken.' }
                $null = Invoke-MrSupportEnroll -InstallToken $InstallToken -ConfigPath $ConfigPath -ServerUrl $ServerUrl -VerboseLog:$VerboseLog
                Write-Host 'Enroll concluido. Token armazenado de forma criptografada (nao exibido).'
            }
            'Ingest' {
                $ok = Invoke-MrSupportIngest -ConfigPath $ConfigPath -ServerUrl $ServerUrl -VerboseLog:$VerboseLog
                if (-not $ok) { exit 1 }
            }
            'Diagnostico' {
                $null = Invoke-MrSupportDiagnostico -ConfigPath $ConfigPath -ServerUrl $ServerUrl -VerboseLog:$VerboseLog
            }
        }
    } catch {
        $mensagem = ConvertTo-MrSupportLogSeguro -Message $_.Exception.Message
        Write-MrSupportLog -Level 'ERROR' -Message $mensagem -Config $cfg
        Write-Host ('Erro: {0}' -f $mensagem)
        exit 1
    }
}

# Quando dot-source por Instalar.ps1/Atualizar.ps1, apenas exporta as funcoes.
$script:MrSupportDotSourced = (($MyInvocation.InvocationName -eq '.') -or (-not [string]::IsNullOrEmpty($MyInvocation.ScriptName)))
if (-not $script:MrSupportDotSourced) { Invoke-MrSupportAgentMain }
