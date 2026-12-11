<#
.SYNOPSIS
Gera um payload SINTETICO (schema 1.0) para validacao da API. Nao envia nada.
Compativel com Windows PowerShell 5.1.
#>
param(
    [string] $OutputPath
)

$ErrorActionPreference = 'Stop'

$payload = [ordered]@{
    schema_version = '1.0'
    coletado_em    = (Get-Date).ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ssZ', [Globalization.CultureInfo]::InvariantCulture)
    agente         = [ordered]@{
        versao   = '1.0.0'
        hostname = 'PC-TESTE-MRSUPPORT'
    }
    sistema = [ordered]@{
        hostname             = 'PC-TESTE-MRSUPPORT'
        nome_amigavel        = $null
        fabricante           = 'Fabricante Ficticio'
        modelo               = 'Modelo Ficticio'
        serial               = 'TESTE-000000'
        sistema_operacional  = 'Windows 10 Pro (TESTE)'
        versao               = '10.0'
        build                = '19045'
        arquitetura          = '64-bit'
        dominio              = 'DOMINIO-TESTE'
        usuario_execucao     = 'SYSTEM'
        uptime_segundos      = 123456
        ultima_inicializacao = (Get-Date).ToUniversalTime().AddDays(-1).ToString('yyyy-MM-ddTHH:mm:ssZ', [Globalization.CultureInfo]::InvariantCulture)
    }
    cpu = [ordered]@{
        modelo             = 'CPU Ficticia (TESTE)'
        nucleos            = 4
        threads            = 8
        utilizacao_percent = 42.5
    }
    memoria = [ordered]@{
        total_bytes          = 17179869184
        utilizada_bytes      = 12884901888
        livre_bytes          = 4294967296
        percentual_utilizada = 75.0
    }
    discos_fisicos = @(
        [ordered]@{ modelo = 'SSD Ficticio (TESTE)'; capacidade_bytes = 512000000000; status_saude = 'OK'; midia_tipo = 'SSD' }
    )
    volumes = @(
        [ordered]@{ unidade = 'C:'; nome_volume = 'OS-TESTE'; sistema_arquivos = 'NTFS'; capacidade_bytes = 512000000000; espaco_livre_bytes = 51200000000; percentual_livre = 10.0 }
    )
    rede = [ordered]@{
        ip         = '192.0.2.10'
        mac        = '00:11:22:33:44:55'
        dns        = @('192.0.2.1')
        gateway    = '192.0.2.1'
        dhcp       = $true
        interfaces = @(
            [ordered]@{ nome = 'Ethernet-TESTE'; status = 'Up'; velocidade_mbps = 1000 }
        )
    }
    processos = @(
        [ordered]@{ nome = 'processo-teste.exe'; pid = 1234; memoria_bytes = 524288000; cpu_percent = 3.2 }
    )
    servicos = @(
        [ordered]@{ nome = 'wuauserv'; nome_amigavel = 'Windows Update (TESTE)'; estado = 'Stopped'; tipo_inicializacao = 'Automatic'; critico = $true }
    )
    eventos = @(
        [ordered]@{ log = 'System'; origem = 'EventLog'; event_id = 6008; nivel = 'error'; mensagem = 'Evento sintetico de teste.'; event_record_id = 12345; timestamp = (Get-Date).ToUniversalTime().AddHours(-2).ToString('yyyy-MM-ddTHH:mm:ssZ', [Globalization.CultureInfo]::InvariantCulture) }
    )
    temporarios = @(
        [ordered]@{ caminho = 'C:\Windows\Temp'; quantidade_arquivos = 120; bytes = 536870912 }
    )
    defender = [ordered]@{
        antivirus_enabled              = $true
        real_time_enabled              = $true
        assinaturas_atualizadas        = $true
        ultima_atualizacao_assinaturas = (Get-Date).ToUniversalTime().AddHours(-5).ToString('yyyy-MM-ddTHH:mm:ssZ', [Globalization.CultureInfo]::InvariantCulture)
    }
    atualizacoes = @(
        [ordered]@{ titulo = 'KB-TESTE-0001'; instalada_em = (Get-Date).ToUniversalTime().AddDays(-1).ToString('yyyy-MM-ddTHH:mm:ssZ', [Globalization.CultureInfo]::InvariantCulture); kb = 'KB-TESTE-0001' }
    )
    dados_adicionais = [ordered]@{
        teste      = $true
        observacao = 'PAYLOAD SINTETICO DE TESTE - NAO REPRESENTA UMA COLETA REAL. Nao enviar a producao.'
    }
}

$json = $payload | ConvertTo-Json -Depth 12
[Console]::Error.WriteLine('ATENCAO: payload SINTETICO de teste (dados_adicionais.teste=true). Nenhuma requisicao sera feita.')

if ($OutputPath) {
    $dir = Split-Path -Parent $OutputPath
    if ($dir -and -not (Test-Path -LiteralPath $dir)) { New-Item -ItemType Directory -Path $dir -Force | Out-Null }
    [IO.File]::WriteAllText($OutputPath, $json, (New-Object -TypeName System.Text.UTF8Encoding -ArgumentList $false))
    Write-Host ("Payload de teste gravado em: {0}" -f $OutputPath)
} else {
    Write-Output $json
}
