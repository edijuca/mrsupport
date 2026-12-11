#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Módulo de limpeza de arquivos temporários do agente Windows.

12 categorias (equivalentes às do RyTuneX), com:
  - varredura de tamanho por categoria (scan);
  - execução seletiva da limpeza;
  - medição antes/depois, para informar o espaço realmente liberado
    (inclusive o liberado por comandos, como Lixeira e caches de navegador).

Somente biblioteca padrão. Nenhuma categoria é executada sem ser explicitamente
selecionada pelo painel. Python 3.8+.
"""

from __future__ import annotations

import ctypes
import glob
import os
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)

# ---------------------------------------------------------------- categorias -
# risco: baixo | medio | alto  (usado apenas para exibição no painel)
CATEGORIAS: list[dict] = [
    {
        "id": "temp",
        "nome": "Arquivos temporários",
        "descricao": "%TEMP%, Temp do Windows, LocalCache/TempState da Store e Xbox",
        "risco": "baixo",
        "paths": [
            "%TEMP%",
            "%windir%\\Temp",
            "%localappdata%\\Packages\\Microsoft.WindowsStore_8wekyb3d8bbwe\\LocalCache",
            "%localappdata%\\Packages\\Microsoft.WindowsStore_8wekyb3d8bbwe\\TempState",
            "%localappdata%\\Packages\\Microsoft.XboxGamingOverlay_8wekyb3d8bbwe\\TempState",
            "%localappdata%\\Packages\\Microsoft.GamingApp_8wekyb3d8bbwe\\TempState",
        ],
    },
    {
        "id": "update",
        "nome": "Cache do Windows Update",
        "descricao": "Download, DataStore, DeliveryOptimization, USOPrivate/USOShared",
        "risco": "medio",
        "paths": [
            "%windir%\\SoftwareDistribution\\Download",
            "%windir%\\SoftwareDistribution\\DataStore",
            "%windir%\\SoftwareDistribution\\DeliveryOptimization",
            "%programdata%\\USOPrivate\\UpdateStore",
            "%programdata%\\USOShared\\Logs",
        ],
        "servicos": ["wuauserv", "bits", "dosvc"],
    },
    {
        "id": "explorer",
        "nome": "Cache do Explorador",
        "descricao": "Miniaturas, ícones, INetCache, WebCache, History e itens recentes",
        "risco": "medio",
        "paths": [
            "%localappdata%\\Microsoft\\Windows\\INetCache",
            "%localappdata%\\Microsoft\\Windows\\WebCache",
            "%localappdata%\\Microsoft\\Windows\\History",
            "%localappdata%\\ConnectedDevicesPlatform",
        ],
        "arquivos": [
            "%localappdata%\\IconCache.db",
            "%localappdata%\\Microsoft\\Windows\\Explorer\\iconcache*",
            "%localappdata%\\Microsoft\\Windows\\Explorer\\thumbcache*",
            "%appdata%\\Microsoft\\Windows\\Recent\\AutomaticDestinations\\*",
            "%appdata%\\Microsoft\\Windows\\Recent\\CustomDestinations\\*",
        ],
        "mata_explorer": True,
    },
    {
        "id": "crashes",
        "nome": "Dumps e relatórios de erro",
        "descricao": "WER ReportQueue/ReportArchive/Temp, Diagnosis, CrashDumps, LiveKernelReports",
        "risco": "baixo",
        "paths": [
            "%programdata%\\Microsoft\\Windows\\WER\\ReportQueue",
            "%programdata%\\Microsoft\\Windows\\WER\\ReportArchive",
            "%programdata%\\Microsoft\\Windows\\WER\\Temp",
            "%programdata%\\Microsoft\\Diagnosis",
            "%localappdata%\\CrashDumps",
            "%windir%\\LiveKernelReports",
        ],
    },
    {
        "id": "browser",
        "nome": "Cache do navegador",
        "descricao": "Cache, Code Cache, GPUCache, ShaderCache, Service Worker e cache2 (Firefox)",
        "risco": "baixo",
        "paths": ["%localappdata%\\Microsoft\\EdgeWebView"],
        "browser": True,
    },
    {
        "id": "shader",
        "nome": "Cache de sombreadores GPU",
        "descricao": "NVIDIA GLCache/DXCache, AMD DxCache, D3DSCache, DirectX, Steam htmlcache",
        "risco": "baixo",
        "paths": [
            "%localappdata%\\NVIDIA\\GLCache",
            "%localappdata%\\NVIDIA\\DXCache",
            "%localappdata%\\AMD\\DxCache",
            "%localappdata%\\D3DSCache",
            "%localappdata%\\Local\\DirectXShaderCache",
            "%localappdata%\\Steam\\htmlcache",
        ],
    },
    {
        "id": "syslogs",
        "nome": "Logs do sistema",
        "descricao": "WinSxS PendingDeletes/Renames, Search data, CBS, DISM, Panther e logs remotos",
        "risco": "medio",
        "paths": [
            "%windir%\\WinSxS\\Temp\\PendingDeletes",
            "%windir%\\WinSxS\\Temp\\PendingRenames",
            "%programdata%\\Microsoft\\Search\\Data\\Applications\\Windows",
        ],
        "arquivos": [
            "%windir%\\Logs\\CBS\\*",
            "%windir%\\Logs\\DISM\\*",
            "%windir%\\Panther\\*",
            "%appdata%\\TeamViewer\\*.log",
            "%appdata%\\AnyDesk\\*.trace",
        ],
        "servicos": ["WSearch"],
    },
    {
        "id": "oemlogs",
        "nome": "Logs OEM e fabricante",
        "descricao": "Logs de suporte Dell, HP, Lenovo, ASUS, Acer e CCM/ccmsetup",
        "risco": "baixo",
        "paths": [
            "%ProgramData%\\Dell\\SARemediation\\log",
            "%ProgramData%\\Dell\\SupportAssist\\logs",
            "%ProgramData%\\Dell\\SupportAssistAgent\\logs",
            "%ProgramData%\\Dell\\UpdateService\\Log",
            "%LocalAppData%\\Dell\\Logs",
            "%ProgramData%\\HP\\SupportFramework\\Logs",
            "%ProgramData%\\HP\\Logs",
            "%LocalAppData%\\HP\\Logs",
            "%ProgramData%\\HP\\HP Support Assistant\\Logs",
            "%ProgramData%\\Lenovo\\ImController\\Logs",
            "%ProgramData%\\Lenovo\\SystemUpdate\\Logs",
            "%ProgramData%\\Lenovo\\Vantage\\Logs",
            "%ProgramData%\\Lenovo\\Modern\\Logs",
            "%LocalAppData%\\Lenovo\\Logs",
            "%ProgramData%\\ASUS\\ASUS System Control Interface\\Log",
            "%ProgramData%\\ASUS\\Logs",
            "%LocalAppData%\\ASUS\\Logs",
            "%ProgramData%\\ASUS\\ArmouryCrate\\Logs",
            "%ProgramData%\\Acer\\Care Center\\Log",
            "%ProgramData%\\Acer\\Logs",
            "%LocalAppData%\\Acer\\Logs",
            "%windir%\\CCM\\Logs",
            "%windir%\\ccmsetup\\Logs",
        ],
    },
    {
        "id": "prefetch",
        "nome": "Windows Prefetch",
        "descricao": "Dados de pré-busca e otimização de inicialização (pode exigir reinício)",
        "risco": "medio",
        "paths": ["%windir%\\Prefetch"],
    },
    {
        "id": "network",
        "nome": "Cache de rede",
        "descricao": "ipconfig /flushdns + netsh winsock reset (pode exigir reinício)",
        "risco": "alto",
        "comandos": ["ipconfig /flushdns", "netsh winsock reset"],
    },
    {
        "id": "recyclebin",
        "nome": "Lixeira",
        "descricao": "Esvazia a Lixeira permanentemente — sem possibilidade de restaurar",
        "risco": "alto",
        "comandos": [
            'PowerShell.exe -NoProfile -Command "Clear-RecycleBin -Force -ErrorAction SilentlyContinue"'
        ],
        "lixeira": True,
    },
    {
        "id": "fontcache",
        "nome": "Cache de fontes",
        "descricao": "Arquivos de cache de renderização de fontes do Windows",
        "risco": "baixo",
        "paths": ["%windir%\\ServiceProfiles\\LocalService\\AppData\\Local\\FontCache"],
        "servicos": ["FontCache"],
    },
]

POR_ID = {c["id"]: c for c in CATEGORIAS}
SELECAO_PADRAO = [
    "temp", "update", "crashes", "browser", "shader", "syslogs", "oemlogs", "fontcache"
]

CACHE_NAVEGADORES = {"Cache", "Code Cache", "GPUCache", "ShaderCache", "Service Worker"}


# --------------------------------------------------------------- utilitários -
def agora() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def expandir(texto: str) -> str:
    """Expande %VARIAVEL% de forma case-insensitive (como o cmd do Windows)."""
    def substituir(match):
        nome = match.group(1)
        for chave, valor in os.environ.items():
            if chave.upper() == nome.upper():
                return valor
        return match.group(0)

    return re.sub(r"%([^%]+)%", substituir, texto)


def rodar_comando(comando: str, timeout: int = 90) -> tuple[int, str]:
    args = ["cmd.exe", "/C", comando] if os.name == "nt" else ["sh", "-c", comando]
    try:
        proc = subprocess.run(
            args,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            timeout=timeout,
            creationflags=NO_WINDOW,
        )
        return proc.returncode, proc.stdout.decode("utf-8", "replace").strip()[:1000]
    except (OSError, subprocess.TimeoutExpired) as exc:
        return -1, str(exc)[:500]


def eh_admin() -> bool:
    if os.name != "nt":
        return True
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def servico_rodando(servico: str) -> bool:
    """Estado real do serviço, para não mexer no que já estava parado."""
    if os.name != "nt":
        return False
    codigo, saida = rodar_comando(f"sc query {servico}")
    if codigo != 0:
        return False
    return re.search(r"STATE\s*:\s*4\s+RUNNING", saida, re.IGNORECASE) is not None


def processo_rodando(nome: str) -> bool:
    if os.name != "nt":
        return False
    codigo, saida = rodar_comando(f'tasklist /FI "IMAGENAME eq {nome}"')
    return codigo == 0 and nome.lower() in saida.lower()


def eh_reparse(caminho: str) -> bool:
    """Detecta junction/symlink do Windows, que não deve ser seguido nem apagado."""
    if os.name != "nt":
        return os.path.islink(caminho)
    try:
        atributos = ctypes.windll.kernel32.GetFileAttributesW(str(caminho))
        if atributos == -1:
            return os.path.islink(caminho)
        return bool(atributos & 0x400)  # FILE_ATTRIBUTE_REPARSE_POINT
    except Exception:
        return os.path.islink(caminho)


def tamanho_diretorio(caminho: str) -> int:
    total = 0
    if not os.path.isdir(caminho):
        return 0
    try:
        for raiz, diretorios, arquivos in os.walk(caminho, followlinks=False):
            # Não entrar em junctions/reparse points (evita loops e apagar alvos externos)
            diretorios[:] = [d for d in diretorios if not eh_reparse(os.path.join(raiz, d))]
            for nome in arquivos:
                try:
                    total += os.path.getsize(os.path.join(raiz, nome))
                except OSError:
                    pass
    except OSError:
        pass
    return total


def tamanho_arquivos(patterns: list[str]) -> int:
    total = 0
    for pattern in patterns:
        for arquivo in glob.glob(expandir(pattern)):
            try:
                if os.path.isfile(arquivo) and not eh_reparse(arquivo):
                    total += os.path.getsize(arquivo)
            except OSError:
                pass
    return total


def dirs_cache_navegador() -> list[str]:
    encontrados = []
    bases = [
        "%localappdata%\\Google\\Chrome\\User Data",
        "%localappdata%\\Microsoft\\Edge\\User Data",
        "%localappdata%\\BraveSoftware\\Brave-Browser\\User Data",
    ]
    for base in bases:
        raiz = expandir(base)
        if not os.path.isdir(raiz):
            continue
        try:
            for perfil in os.scandir(raiz):
                if not perfil.is_dir(follow_symlinks=False) or eh_reparse(perfil.path):
                    continue
                for nome in CACHE_NAVEGADORES:
                    caminho = os.path.join(perfil.path, nome)
                    if os.path.isdir(caminho) and not eh_reparse(caminho):
                        encontrados.append(caminho)
        except OSError:
            pass

    for base in ("%appdata%\\Mozilla\\Firefox\\Profiles", "%localappdata%\\Mozilla\\Firefox\\Profiles"):
        raiz = expandir(base)
        if not os.path.isdir(raiz):
            continue
        try:
            for perfil in os.scandir(raiz):
                if not perfil.is_dir(follow_symlinks=False) or eh_reparse(perfil.path):
                    continue
                caminho = os.path.join(perfil.path, "cache2")
                if os.path.isdir(caminho) and not eh_reparse(caminho):
                    encontrados.append(caminho)
        except OSError:
            pass
    return encontrados


class _SHQUERYRBINFO(ctypes.Structure):
    _fields_ = [
        ("cbSize", ctypes.c_uint),
        ("i64Size", ctypes.c_longlong),
        ("i64NumItems", ctypes.c_longlong),
    ]


def tamanho_lixeira() -> int:
    if os.name != "nt":
        return 0
    try:
        info = _SHQUERYRBINFO()
        info.cbSize = ctypes.sizeof(_SHQUERYRBINFO)
        if ctypes.windll.shell32.SHQueryRecycleBinW(None, ctypes.byref(info)) == 0:
            return max(0, info.i64Size)
    except Exception:
        pass
    return 0


def tamanho_categoria(categoria: dict) -> int:
    total = 0
    for raw in categoria.get("paths", []):
        total += tamanho_diretorio(expandir(raw))
    total += tamanho_arquivos(categoria.get("arquivos", []))
    if categoria.get("browser"):
        total += sum(tamanho_diretorio(p) for p in dirs_cache_navegador())
    if categoria.get("lixeira"):
        total += tamanho_lixeira()
    return total


# ------------------------------------------------------------------- scan ----
def escanear() -> list[dict]:
    """Mede o tamanho recolhível de cada categoria. Não apaga nada."""
    resultados = []
    for cat in CATEGORIAS:
        item = {
            "id": cat["id"],
            "nome": cat["nome"],
            "descricao": cat["descricao"],
            "risco": cat["risco"],
            "tamanho_bytes": 0,
            "erro": "",
        }
        try:
            item["tamanho_bytes"] = tamanho_categoria(cat)
            if item["tamanho_bytes"] == 0 and not (
                cat.get("paths") or cat.get("arquivos") or cat.get("browser") or cat.get("lixeira")
            ):
                item["erro"] = "Somente comandos (sem arquivos para medir)"
        except Exception as exc:
            item["erro"] = str(exc)[:300]
        resultados.append(item)
    return resultados


# ---------------------------------------------------------------- limpeza ----
def _remover_diretorio(caminho: str) -> None:
    """Remove um diretório inteiro; ignora arquivos bloqueados."""
    if not os.path.isdir(caminho) or eh_reparse(caminho):
        return
    shutil.rmtree(caminho, ignore_errors=True)


def _remover_arquivos(patterns: list[str]) -> None:
    for pattern in patterns:
        for arquivo in glob.glob(expandir(pattern)):
            try:
                if os.path.isfile(arquivo) and not eh_reparse(arquivo):
                    os.remove(arquivo)
            except OSError:
                pass


def executar(ids: list[str], dry_run: bool = False) -> dict:
    """
    Executa a limpeza das categorias informadas.

    Retorna um resumo com tamanho antes/depois por categoria, erros e sucesso.
    `dry_run=True` mede e simula sem apagar nada (útil para teste).
    """
    iniciada_em = agora()
    selecionadas = [POR_ID[i] for i in ids if i in POR_ID]
    if not selecionadas:
        return {
            "iniciada_em": iniciada_em,
            "finalizada_em": agora(),
            "sucesso": False,
            "mensagem": "Nenhuma categoria válida selecionada",
            "resultados": [],
            "total_limpo_bytes": 0,
            "categorias": [],
            "dry_run": dry_run,
        }
    if not dry_run and not eh_admin():
        return {
            "iniciada_em": iniciada_em,
            "finalizada_em": agora(),
            "sucesso": False,
            "mensagem": "É necessário executar o agente como Administrador",
            "resultados": [],
            "total_limpo_bytes": 0,
            "categorias": [c["id"] for c in selecionadas],
            "dry_run": dry_run,
        }

    servicos = sorted(
        {s for cat in selecionadas for s in cat.get("servicos", [])},
        key=str.lower,
    )
    # Só parar — e depois restaurar — serviços que realmente estavam ativos.
    estados = {s: (False if dry_run else servico_rodando(s)) for s in servicos}
    restaurar = {s for s, ativo in estados.items() if ativo}
    explorer_ativo = (
        False if dry_run else (
            any(cat.get("mata_explorer") for cat in selecionadas)
            and processo_rodando("explorer.exe")
        )
    )
    resultados = []
    total_limpo = 0
    erros = []
    avisos = []

    try:
        for servico in sorted(restaurar):
            codigo, saida = rodar_comando(f"net stop {servico} /y")
            if codigo != 0:
                erros.append(f"net stop {servico}: {saida or codigo}")

        if explorer_ativo:
            rodar_comando("taskkill /F /IM explorer.exe")

        for cat in selecionadas:
            antes = tamanho_categoria(cat)
            if not dry_run:
                for raw in cat.get("paths", []):
                    _remover_diretorio(expandir(raw))
                _remover_arquivos(cat.get("arquivos", []))
                if cat.get("browser"):
                    for caminho in dirs_cache_navegador():
                        _remover_diretorio(caminho)
                for comando in cat.get("comandos", []):
                    codigo, saida = rodar_comando(comando)
                    if codigo != 0 and saida:
                        erros.append(f"{cat['id']}: {saida}")
            depois = tamanho_categoria(cat)
            # Categorias que só executam comando (ex.: rede) não têm bytes para medir.
            limpo = max(0, antes - depois)
            total_limpo += limpo
            resultados.append(
                {
                    "id": cat["id"],
                    "nome": cat["nome"],
                    "antes_bytes": antes,
                    "depois_bytes": depois,
                    "limpo_bytes": limpo,
                }
            )
    finally:
        if explorer_ativo:
            rodar_comando("start %SystemRoot%\\explorer.exe")
        for servico in sorted(restaurar):
            codigo, saida = rodar_comando(f"net start {servico}")
            if codigo != 0:
                erros.append(f"net start {servico}: {saida or codigo}")

    selecionadas_ids = {c["id"] for c in selecionadas}
    if "network" in selecionadas_ids:
        avisos.append("netsh winsock reset pode exigir reinício do Windows")
    if "recyclebin" in selecionadas_ids:
        avisos.append("A Lixeira foi esvaziada permanentemente")

    mensagens = erros[:8] + avisos
    if not mensagens:
        mensagens = [
            "Simulação (dry-run), nada foi apagado" if dry_run else "Limpeza concluída"
        ]

    return {
        "iniciada_em": iniciada_em,
        "finalizada_em": agora(),
        "sucesso": not erros,
        "mensagem": " | ".join(mensagens),
        "resultados": resultados,
        "total_limpo_bytes": total_limpo,
        "categorias": [c["id"] for c in selecionadas],
        "dry_run": dry_run,
    }


def formatar_bytes(bytes_valor: int) -> str:
    try:
        valor = float(bytes_valor)
    except (TypeError, ValueError):
        return "—"
    if valor <= 0:
        return "0 B"
    for unidade in ("B", "KB", "MB", "GB", "TB"):
        if valor < 1024 or unidade == "TB":
            return f"{valor:.0f} B" if unidade == "B" else f"{valor:.1f} {unidade}"
        valor /= 1024
    return "—"


if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser(description="Varredura/limpeza de temporários")
    ap.add_argument("--scan", action="store_true", help="Mostra o tamanho por categoria")
    ap.add_argument("--limpar", nargs="*", help="IDs das categorias a limpar")
    ap.add_argument("--dry-run", action="store_true", help="Simula sem apagar")
    args = ap.parse_args()

    if args.limpar is not None:
        res = executar(args.limpar, dry_run=args.dry_run or os.name != "nt")
        print(res["mensagem"])
        for r in res["resultados"]:
            print(f"{r['id']:12} {formatar_bytes(r['limpo_bytes'])}")
        print("Total:", formatar_bytes(res["total_limpo_bytes"]))
    else:
        for item in escanear():
            print(f"{item['id']:12} {formatar_bytes(item['tamanho_bytes']):>10}  {item['nome']}")
