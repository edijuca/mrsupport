#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Módulo de diagnóstico de falhas do Windows.
Coleta: Event Viewer (IDs críticos), Reliability Monitor, Minidumps, BSOD, memória.
Somente biblioteca padrão. Python 3.8+.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)

# IDs de evento críticos do Kernel-Power / System
EVENTOS_CRITICOS = {
    41: "Kernel-Power: Sistema reiniciado sem desligamento limpo (perda de energia, BSOD, crash)",
    11: "Disk: Erro de controlador/disco (bad block, falha de E/S)",
    68: "Kernel-Power: Desligamento inesperado (relacionado a 41)",
    6008: "EventLog: Desligamento inesperado anterior",
    1001: "Bugcheck: BSOD / Verificação de erro (código de parada salvo)",
    1003: "Erro de driver / falha de paginação",
    7000: "Service Control Manager: Serviço falhou ao iniciar",
    7001: "Service Control Manager: Dependência de serviço falhou",
    7023: "Service Control Manager: Serviço terminou com erro",
    7024: "Service Control Manager: Serviço terminou inesperadamente",
    7031: "Service Control Manager: Serviço excedeu limite de reinícios",
    7034: "Service Control Manager: Serviço atingiu limite de reinícios",
    56: "Kernel-Power: Hibernação falhou",
    58: "Disk: Aviso de setor defeituoso (CHKDSK recomendado)",
    129: "Storport: Reset de controlador de armazenamento",
    153: "Disk: Operação de E/S reenviada (retry)",
    157: "Disk: Disco não responde (timeout)",
    219: "Kernel-PnP: Driver não carregou para dispositivo",
    383: "DxgKrnl: Falha de driver gráfico (TDR)",
    4101: "Kernel-Power: Resumo de estado de energia",
    4102: "Kernel-Power: Transição de estado de energia",
}

# IDs de Bugcheck (BSOD) comuns
BUGCHECK_COMUNS = {
    0x0000007E: "SYSTEM_THREAD_EXCEPTION_NOT_HANDLED",
    0x000000D1: "DRIVER_IRQL_NOT_LESS_OR_EQUAL",
    0x00000050: "PAGE_FAULT_IN_NONPAGED_AREA",
    0x0000001E: "KMODE_EXCEPTION_NOT_HANDLED",
    0x0000003B: "SYSTEM_SERVICE_EXCEPTION",
    0x000000C2: "BAD_POOL_CALLER",
    0x0000009F: "DRIVER_POWER_STATE_FAILURE",
    0x000000A0: "INTERNAL_POWER_ERROR",
    0x000000BE: "ATTEMPTED_WRITE_TO_READONLY_MEMORY",
    0x000000C4: "DRIVER_VERIFIER_DETECTED_VIOLATION",
    0x000000F4: "CRITICAL_OBJECT_TERMINATION",
    0x000000EF: "CRITICAL_PROCESS_DIED",
    0x00000133: "DPC_WATCHDOG_VIOLATION",
    0x00000139: "KERNEL_SECURITY_CHECK_FAILURE",
    0x00000154: "UNEXPECTED_STORE_EXCEPTION",
    0x0000018B: "SECURE_BOOT_VIOLATION",
}


def _decode(data: bytes) -> str:
    for enc in ("utf-8", "cp1252", "latin-1"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", "replace")


def rodar_comando(args: list[str], timeout: int = 60) -> dict:
    try:
        proc = subprocess.run(
            args,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=timeout,
            creationflags=NO_WINDOW,
        )
    except FileNotFoundError:
        return {"ok": False, "saida": "", "erro": f"Comando não encontrado: {args[0]}", "codigo": -1}
    except subprocess.TimeoutExpired:
        return {"ok": False, "saida": "", "erro": f"Timeout após {timeout}s", "codigo": -2}
    except OSError as exc:
        return {"ok": False, "saida": "", "erro": str(exc), "codigo": -3}

    saida = _decode(proc.stdout).strip()
    erro = _decode(proc.stderr).strip()
    return {"ok": proc.returncode == 0 or bool(saida), "saida": saida, "erro": erro, "codigo": proc.returncode}


def powershell(script: str, timeout: int = 60) -> dict:
    return rodar_comando([
        "powershell.exe", "-NoProfile", "-NonInteractive",
        "-ExecutionPolicy", "Bypass", "-Command", script
    ], timeout)


def extrair_json_ps(resultado: dict):
    bruto = resultado.get("saida", "").strip()
    if not bruto:
        return None
    try:
        return json.loads(bruto)
    except json.JSONDecodeError:
        pass
    import re
    match = re.search(r"[\\[{].*[\\]}]", bruto, re.S)
    if match:
        try:
            return json.loads(match.group(0))
        except json.JSONDecodeError:
            return None
    return None


def agora_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def coletar_eventos_criticos(horas: int = 72) -> list[dict]:
    """
    Coleta eventos críticos do System log nas últimas N horas.
    Usa Get-WinEvent com filtro XPath para performance.
    """
    ids = ",".join(str(i) for i in EVENTOS_CRITICOS.keys())
    script = f"""
$horas = {horas}
$inicio = (Get-Date).AddHours(-$horas)
$ids = @({ids})
$filtro = "<QueryList><Query Id='0'><Select Path='System'>*[System[(Level=1 or Level=2 or Level=3) and TimeCreated[@SystemTime>='$($inicio.ToString('o'))'] and (EventID=$ids)]]</Select></QueryList>"
try {{
    $eventos = Get-WinEvent -FilterXml $filtro -ErrorAction Stop | Sort-Object TimeCreated -Descending
    $eventos | Select-Object Id, LevelDisplayName, ProviderName, TimeCreated, Message | ConvertTo-Json -Compress -Depth 3
}} catch {{
    Write-Error $_.Exception.Message
}}
"""
    r = powershell(script, timeout=120)
    dados = extrair_json_ps(r)
    if not dados:
        return [{"_erro": r.get("erro") or r.get("saida") or "sem dados"}]
    eventos = []
    for evt in dados if isinstance(dados, list) else [dados]:
        if not isinstance(evt, dict):
            continue
        eid = evt.get("Id")
        eventos.append({
            "id": eid,
            "nome": EVENTOS_CRITICOS.get(eid, f"Evento {eid}"),
            "nivel": evt.get("LevelDisplayName"),
            "provedor": evt.get("ProviderName"),
            "timestamp": evt.get("TimeCreated"),
            "mensagem": (evt.get("Message") or "")[:2000],
        })
    return eventos


def coletar_bugchecks() -> list[dict]:
    """Coleta BSODs (Event ID 1001 / Bugcheck) do System log."""
    script = """
$filtro = "<QueryList><Query Id='0'><Select Path='System'>*[System[EventID=1001]]</Select></QueryList>"
try {
    $eventos = Get-WinEvent -FilterXml $filtro -ErrorAction Stop | Sort-Object TimeCreated -Descending
    $eventos | Select-Object Id, TimeCreated, Message | ConvertTo-Json -Compress -Depth 3
} catch {
    Write-Error $_.Exception.Message
}
"""
    r = powershell(script, timeout=120)
    dados = extrair_json_ps(r)
    if not dados:
        return [{"_erro": r.get("erro") or "sem dados"}]
    bugs = []
    for evt in dados if isinstance(dados, list) else [dados]:
        if not isinstance(evt, dict):
            continue
        msg = evt.get("Message") or ""
        # Extrai código de bugcheck da mensagem
        codigos = re.findall(r"0x[0-9A-Fa-f]{8}", msg)
        bugchecks = []
        for c in codigos:
            try:
                val = int(c, 16)
                bugchecks.append({"codigo": c, "nome": BUGCHECK_COMUNS.get(val, "Desconhecido")})
            except ValueError:
                pass
        bugs.append({
            "timestamp": evt.get("TimeCreated"),
            "bugchecks": bugchecks,
            "mensagem": msg[:3000],
        })
    return bugs


def coletar_minidumps() -> list[dict]:
    """Lista arquivos de minidump e memory.dmp."""
    caminhos = [
        r"%windir%\Minidump",
        r"%windir%\MEMORY.DMP",
        r"%windir%\LiveKernelReports",
    ]
    resultados = []
    for raw in caminhos:
        expandido = os.path.expandvars(raw)
        if os.path.isdir(expandido):
            try:
                for nome in os.listdir(expandido):
                    caminho = os.path.join(expandido, nome)
                    if os.path.isfile(caminho):
                        stat = os.stat(caminho)
                        resultados.append({
                            "caminho": caminho,
                            "nome": nome,
                            "tamanho_bytes": stat.st_size,
                            "modificado_em": datetime.fromtimestamp(stat.st_mtime, timezone.utc).isoformat(),
                        })
            except OSError:
                pass
        elif os.path.isfile(expandido):
            try:
                stat = os.stat(expandido)
                resultados.append({
                    "caminho": expandido,
                    "nome": os.path.basename(expandido),
                    "tamanho_bytes": stat.st_size,
                    "modificado_em": datetime.fromtimestamp(stat.st_mtime, timezone.utc).isoformat(),
                })
            except OSError:
                pass
    return resultados


def coletar_confiabilidade() -> list[dict]:
    """
    Coleta dados do Monitor de Confiabilidade (RAC - Reliability Analysis Component).
    Usa WMI Win32_ReliabilityRecords.
    """
    script = """
try {
    $registros = Get-CimInstance -Namespace root/wmi -ClassName Win32_ReliabilityRecords -ErrorAction Stop
    $registros | Select-Object RecordType, Source, EventDate, Description, Time, UserName | ConvertTo-Json -Compress -Depth 3
} catch {
    Write-Error $_.Exception.Message
}
"""
    r = powershell(script, timeout=120)
    dados = extrair_json_ps(r)
    if not dados:
        return [{"_erro": r.get("erro") or "sem dados (WMI não disponível)"}]
    registros = []
    for reg in dados if isinstance(dados, list) else [dados]:
        if not isinstance(reg, dict):
            continue
        registros.append({
            "tipo": reg.get("RecordType"),
            "fonte": reg.get("Source"),
            "data_evento": reg.get("EventDate"),
            "descricao": reg.get("Description"),
            "tempo": reg.get("Time"),
            "usuario": reg.get("UserName"),
        })
    return registros[-100:]  # últimos 100


def coletar_diagnostico_memoria() -> dict:
    """Verifica status do Windows Memory Diagnostic (mdsched)."""
    script = """
try {
    $tarefa = Get-ScheduledTask -TaskName "Microsoft\\Windows\\MemoryDiagnostic\\RunFullMemoryDiagnostic" -ErrorAction SilentlyContinue
    $ultimo = Get-WinEvent -FilterHashtable @{LogName='System'; ProviderName='Microsoft-Windows-MemoryDiagnostics-Results'} -MaxEvents 1 -ErrorAction SilentlyContinue
    @{
        TarefaAgendada = if ($tarefa) $tarefa.State else 'NaoEncontrada'
        UltimoResultado = if ($ultimo) $ultimo.Message else 'Nenhum'
    } | ConvertTo-Json -Compress
} catch {
    Write-Error $_.Exception.Message
}
"""
    r = powershell(script, timeout=60)
    dados = extrair_json_ps(r)
    if not dados:
        return {"_erro": r.get("erro") or "sem dados"}
    return dados if isinstance(dados, dict) else {}


def coletar_tudo_falhas() -> dict:
    """Coleta completa de diagnósticos de falhas."""
    return {
        "eventos_criticos": coletar_eventos_criticos(72),      # últimas 72h
        "bugchecks": coletar_bugchecks(),                      # BSODs
        "minidumps": coletar_minidumps(),                      # arquivos de dump
        "confiabilidade": coletar_confiabilidade(),            # Reliability Monitor
        "memoria_diagnostico": coletar_diagnostico_memoria(),  # Memory Diagnostic
        "coletado_em": agora_iso(),
    }


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="Diagnóstico de falhas do Windows")
    ap.add_argument("--eventos", type=int, default=72, help="Horas para buscar eventos")
    ap.add_argument("--json", action="store_true", help="Saída JSON")
    args = ap.parse_args()

    resultado = {
        "eventos_criticos": coletar_eventos_criticos(args.eventos),
        "bugchecks": coletar_bugchecks(),
        "minidumps": coletar_minidumps(),
        "confiabilidade": coletar_confiabilidade(),
        "memoria_diagnostico": coletar_diagnostico_memoria(),
        "coletado_em": agora_iso(),
    }

    if args.json:
        print(json.dumps(resultado, ensure_ascii=False, indent=2))
    else:
        print(f"Eventos críticos: {len(resultado['eventos_criticos'])}")
        print(f"Bugchecks (BSOD): {len(resultado['bugchecks'])}")
        print(f"Minidumps: {len(resultado['minidumps'])}")
        print(f"Registros confiabilidade: {len(resultado['confiabilidade'])}")
        print(f"Memória diagnóstico: {resultado['memoria_diagnostico'].get('UltimoResultado', 'N/A')[:80] if isinstance(resultado['memoria_diagnostico'], dict) else 'erro'}")