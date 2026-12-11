#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
AGENTE DE INVENTÁRIO — roda em cada computador Windows.

Coleta:
  - systeminfo
  - msinfo32 /report
  - Win32_BIOS (via PowerShell/CIM)
  - Win32_PhysicalMemory (via PowerShell/CIM)
  - Get-PhysicalDisk (via PowerShell, com fallback para Win32_DiskDrive)
  - powercfg /batteryreport
  - slmgr /dli (via cscript, para sair em texto em vez de janela)
  - 12 categorias de arquivos temporários (via limpeza_temp.py)

Depois envia tudo para o servidor central. Guarda a última coleta em cache,
então o servidor responde na hora; o painel pode pedir nova coleta, nova
varredura de temporários ou a execução da limpeza.

Uso:
    python agente.py                       # inicia o agente em segundo plano (loop)
    python agente.py --once                # coleta, envia e sai (teste rápido)
    python agente.py --servidor http://192.168.1.10:8000 --token MEU_SEGREDO

Somente biblioteca padrão. Python 3.8+.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import re
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path

import limpeza_temp
import falhas_windows

# ---------------------------------------------------------------- config ----
SERVER_URL = os.environ.get("INVENTARIO_URL", "http://127.0.0.1:8000").rstrip("/")
TOKEN = os.environ.get("INVENTARIO_TOKEN", "troque-este-token")
INTERVALO = int(os.environ.get("INVENTARIO_INTERVALO", "30"))
CACHE_FILE = Path(__file__).with_name("agente_cache.json")
VERSAO = "1.1"

TIMEOUT = 120
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)

_SEMENTE = "|".join(
    [
        platform.node(),
        os.environ.get("COMPUTERNAME", ""),
        os.environ.get("USERDOMAIN", ""),
    ]
)
AGENTE_ID = "pc-" + hashlib.sha256(_SEMENTE.encode("utf-8", "replace")).hexdigest()[:10]


# --------------------------------------------------------------- utilitários -
def _decode(data: bytes) -> str:
    """Decodifica saída de comandos Windows (OEM/ANSI/UTF-8)."""
    for enc in ("utf-8", "cp1252", "latin-1"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", "replace")


def executar(args: list[str], timeout: int = TIMEOUT) -> dict:
    """Executa um comando e devolve {'ok', 'saida', 'erro', 'codigo'}."""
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
        return {"ok": False, "saida": "", "erro": f"Timeout após {timeout}s: {' '.join(args)}", "codigo": -2}
    except OSError as exc:
        return {"ok": False, "saida": "", "erro": str(exc), "codigo": -3}

    saida = _decode(proc.stdout).strip()
    erro = _decode(proc.stderr).strip()
    return {
        "ok": proc.returncode == 0 or bool(saida),
        "saida": saida,
        "erro": erro,
        "codigo": proc.returncode,
    }


def powershell(script: str, timeout: int = TIMEOUT) -> dict:
    return executar(
        [
            "powershell.exe",
            "-NoProfile",
            "-NonInteractive",
            "-ExecutionPolicy",
            "Bypass",
            "-Command",
            script,
        ],
        timeout,
    )


def json_do_powershell(resultado: dict):
    """Extrai um objeto/lista JSON da saída do PowerShell."""
    bruto = resultado.get("saida", "").strip()
    if not bruto:
        return None
    try:
        return json.loads(bruto)
    except json.JSONDecodeError:
        pass
    match = re.search(r"[\[{].*[\]}]", bruto, re.S)
    if match:
        try:
            return json.loads(match.group(0))
        except json.JSONDecodeError:
            return None
    return None


def como_lista(valor):
    if valor is None:
        return []
    return valor if isinstance(valor, list) else [valor]


def gb(valor):
    try:
        return round(int(valor) / (1024 ** 3), 2)
    except (TypeError, ValueError):
        return None


def pares_chave_valor(texto: str) -> dict:
    dados = {}
    for linha in texto.splitlines():
        if ":" in linha:
            chave, valor = linha.split(":", 1)
            if chave.strip() and valor.strip():
                dados[chave.strip()] = valor.strip()
    return dados


def ip_local() -> str:
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        return s.getsockname()[0]
    except OSError:
        return ""
    finally:
        s.close()


# ---------------------------------------------------------------- coletores -
def coletar_systeminfo() -> dict:
    r = executar(["systeminfo"], timeout=90)
    if not r["saida"]:
        return {"_erro": r["erro"] or "sem saída"}
    return {
        "resumo": pares_chave_valor(r["saida"]),
        "bruto": r["saida"][:10000],
    }


def coletar_msinfo32() -> dict:
    with tempfile.TemporaryDirectory() as tmp:
        arquivo = os.path.join(tmp, "msinfo.txt")
        r = executar(["msinfo32", "/report", arquivo], timeout=150)
        if not os.path.isfile(arquivo):
            return {"_erro": r["erro"] or "msinfo32 não gerou o relatório"}
        try:
            texto = Path(arquivo).read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            return {"_erro": str(exc)}

    secoes: dict[str, dict] = {}
    secao = "Sem seção"
    for linha in texto.splitlines():
        if not linha.strip():
            continue
        if "\t" in linha:
            chave, valor = linha.split("\t", 1)
            secoes.setdefault(secao, {})
            if len(secoes[secao]) < 200:
                secoes[secao][chave.strip()] = valor.strip()
        else:
            secao = linha.strip()
            secoes.setdefault(secao, {})

    return {"secoes": secoes, "bruto": texto[:10000]}


def coletar_bios() -> dict:
    script = (
        "Get-CimInstance Win32_BIOS | "
        "Select-Object Manufacturer,SMBIOSBIOSVersion,SerialNumber,ReleaseDate,Version | "
        "ConvertTo-Json -Compress -Depth 3"
    )
    r = powershell(script)
    dados = json_do_powershell(r)
    itens = como_lista(dados)
    if not itens:
        return {"_erro": r["erro"] or "Win32_BIOS sem dados"}
    return itens[0]


def coletar_memoria() -> list:
    script = (
        "Get-CimInstance Win32_PhysicalMemory | "
        "Select-Object BankLabel,DeviceLocator,Capacity,Speed,ConfiguredClockSpeed,"
        "Manufacturer,PartNumber,SerialNumber,Type,FormFactor | "
        "ConvertTo-Json -Compress -Depth 3"
    )
    r = powershell(script)
    dados = json_do_powershell(r)
    if not dados:
        return [{"_erro": r["erro"] or "Win32_PhysicalMemory sem dados"}]
    modulos = []
    for item in como_lista(dados):
        if isinstance(item, dict):
            item["CapacityGB"] = gb(item.get("Capacity"))
        modulos.append(item)
    return modulos


def coletar_discos() -> list:
    script = (
        "Get-PhysicalDisk | "
        "Select-Object FriendlyName,MediaType,Size,HealthStatus,OperationalStatus,"
        "Model,SerialNumber,BusType | ConvertTo-Json -Compress -Depth 3"
    )
    r = powershell(script)
    dados = json_do_powershell(r)

    if not dados:  # fallback para Windows sem o módulo Storage
        script = (
            "Get-CimInstance Win32_DiskDrive | "
            "Select-Object Model,SerialNumber,Size,MediaType,InterfaceType,Status | "
            "ConvertTo-Json -Compress -Depth 3"
        )
        r = powershell(script)
        dados = json_do_powershell(r)

    if not dados:
        return [{"_erro": r["erro"] or "Nenhum disco encontrado"}]
    discos = []
    for item in como_lista(dados):
        if isinstance(item, dict):
            item["SizeGB"] = gb(item.get("Size"))
        discos.append(item)
    return discos


class _TabelaHTML(HTMLParser):
    """Coleta linhas/células de tabelas HTML (para o relatório da bateria)."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.linhas: list[list[str]] = []
        self._linha = None
        self._celula = None

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self._linha = []
        elif tag in ("td", "th") and self._linha is not None:
            self._celula = []

    def handle_data(self, data):
        if self._celula is not None:
            self._celula.append(data)

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self._celula is not None and self._linha is not None:
            self._linha.append(" ".join("".join(self._celula).split()))
            self._celula = None
        elif tag == "tr" and self._linha is not None:
            if any(self._linha):
                self.linhas.append(self._linha)
            self._linha = None


def coletar_bateria() -> dict:
    with tempfile.TemporaryDirectory() as tmp:
        arquivo = os.path.join(tmp, "battery.html")
        r = executar(
            ["powercfg", "/batteryreport", "/output", arquivo, "/duration", "1"],
            timeout=120,
        )
        if not os.path.isfile(arquivo):
            mensagem = r["saida"] or r["erro"] or "sem bateria ou comando indisponível"
            return {"disponivel": False, "mensagem": mensagem.strip()[:500]}
        try:
            html = Path(arquivo).read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            return {"disponivel": False, "mensagem": str(exc)}

    tabela = _TabelaHTML()
    try:
        tabela.feed(html)
    except Exception:
        pass

    rotulos = {
        "DESIGN CAPACITY": "capacidade_projetada",
        "CAPACIDADE DE PROJETO": "capacidade_projetada",
        "FULL CHARGE CAPACITY": "capacidade_carga_completa",
        "CAPACIDADE DE CARGA COMPLETA": "capacidade_carga_completa",
        "CYCLE COUNT": "ciclos",
        "CONTAGEM DE CICLOS": "ciclos",
        "BATTERY LIFE": "vida_bateria_recente",
        "VIDA DA BATERIA": "vida_bateria_recente",
    }
    resumo = {}
    for linha in tabela.linhas:
        for i in range(len(linha) - 1):
            rotulo = linha[i].strip().rstrip(":").upper()
            if rotulo in rotulos and linha[i + 1].strip():
                resumo[rotulos[rotulo]] = linha[i + 1].strip()

    return {
        "disponivel": True,
        "resumo": resumo,
        "observacao": "" if resumo else "Relatório gerado, mas nenhum campo reconhecido.",
    }


def coletar_licenca() -> dict:
    # slmgr.vbs /dli abre uma janela; com cscript a saída vem em texto.
    windir = os.environ.get("WINDIR", r"C:\Windows")
    vbs = os.path.join(windir, "System32", "slmgr.vbs")
    r = executar(["cscript", "//Nologo", vbs, "/dli"], timeout=60)
    texto = r["saida"] or r["erro"]
    if not texto:
        return {"_erro": "slmgr /dli não retornou dados"}
    return {"resumo": pares_chave_valor(texto), "bruto": texto[:4000]}


def coletar_falhas() -> dict:
    """Coleta diagnósticos de falhas do Windows (eventos, BSOD, minidumps, etc.)."""
    try:
        return falhas_windows.coletar_tudo_falhas()
    except Exception as exc:
        return {"_erro": f"Falha ao coletar diagnósticos: {exc}"}


def coletar_tudo() -> dict:
    agora = datetime.now(timezone.utc).isoformat(timespec="seconds")
    return {
        "agente_id": AGENTE_ID,
        "hostname": platform.node(),
        "usuario": os.environ.get("USERNAME") or os.environ.get("USER") or "",
        "dominio": os.environ.get("USERDOMAIN") or "",
        "ip": ip_local(),
        "sistema_operacional": platform.platform(),
        "coletado_em": agora,
        "versao_agente": VERSAO,
        "systeminfo": coletar_systeminfo(),
        "msinfo32": coletar_msinfo32(),
        "bios": coletar_bios(),
        "memoria": coletar_memoria(),
        "discos": coletar_discos(),
        "bateria": coletar_bateria(),
        "licenca": coletar_licenca(),
        "falhas": coletar_falhas(),
        "limpeza": {
            "categorias": [],
            "escaneado_em": None,
            "ultima_execucao": None,
        },
    }


# -------------------------------------------------------------- comunicação -
def _headers() -> dict:
    return {
        "Content-Type": "application/json; charset=utf-8",
        "X-Agent-Token": TOKEN,
    }


def api_get(caminho: str):
    req = urllib.request.Request(SERVER_URL + caminho, headers=_headers(), method="GET")
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        print(f"[ERRO] GET {caminho}: HTTP {exc.code}")
    except (urllib.error.URLError, OSError, json.JSONDecodeError) as exc:
        print(f"[ERRO] GET {caminho}: {exc}")
    return None


def api_post(caminho: str, payload: dict):
    corpo = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        SERVER_URL + caminho, data=corpo, headers=_headers(), method="POST"
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        print(f"[ERRO] POST {caminho}: HTTP {exc.code}")
    except (urllib.error.URLError, OSError, json.JSONDecodeError) as exc:
        print(f"[ERRO] POST {caminho}: {exc}")
    return None


def carregar_cache() -> dict | None:
    try:
        dados = json.loads(CACHE_FILE.read_text(encoding="utf-8"))
        return dados if isinstance(dados, dict) and dados.get("agente_id") == AGENTE_ID else None
    except (OSError, json.JSONDecodeError):
        return None


def salvar_cache(dados: dict) -> None:
    tmp = CACHE_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(dados, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, CACHE_FILE)


# ------------------------------------------------------------ limpeza/tarefas -
def escanear_limpeza(dados: dict) -> None:
    """Atualiza o tamanho das 12 categorias no relatório do agente."""
    print("Escaneando arquivos temporários...")
    anterior = dados.get("limpeza") or {}
    dados["limpeza"] = {
        "categorias": limpeza_temp.escanear(),
        "escaneado_em": limpeza_temp.agora(),
        "ultima_execucao": anterior.get("ultima_execucao"),
    }
    salvar_cache(dados)


def processar_tarefas(dados: dict, tarefas: dict) -> None:
    """Executa as solicitações vindas do painel e reporta cada resultado."""
    if not isinstance(tarefas, dict):
        return

    if tarefas.get("atualizar"):
        print("Atualização solicitada pelo painel. Coletando novamente...")
        limpeza_atual = dados.get("limpeza")
        atualizado = coletar_tudo()
        if limpeza_atual is not None:
            atualizado["limpeza"] = limpeza_atual
        dados.clear()
        dados.update(atualizado)
        salvar_cache(dados)
        api_post("/api/reportar", dados)

    if tarefas.get("escanear") or not (dados.get("limpeza") or {}).get("categorias"):
        escanear_limpeza(dados)
        api_post("/api/reportar", dados)

    ids = tarefas.get("limpar")
    if isinstance(ids, list) and ids:
        print(f"Limpeza solicitada pelo painel: {', '.join(ids)}")
        # Em Windows o agente roda como Administrador (tarefa agendada /rl HIGHEST).
        resultado = limpeza_temp.executar(ids, dry_run=(os.name != "nt"))
        limpeza = dados.setdefault("limpeza", {})
        limpeza["ultima_execucao"] = resultado
        salvar_cache(dados)
        api_post("/api/reportar", dados)

        escanear_limpeza(dados)  # mostra os tamanhos já reduzidos no painel
        api_post("/api/reportar", dados)
        print("Limpeza finalizada:", resultado["mensagem"])


# ------------------------------------------------------------ auto-update ----
def _sha256_arquivo(caminho: Path) -> str:
    import hashlib
    h = hashlib.sha256()
    try:
        with caminho.open("rb") as f:
            for chunk in iter(lambda: f.read(8192), b""):
                h.update(chunk)
        return "sha256:" + h.hexdigest()
    except OSError:
        return ""


def verificar_atualizacoes() -> dict | None:
    """Consulta o servidor por nova versão. Retorna dict com info ou None se erro/atualizado."""
    try:
        req = urllib.request.Request(SERVER_URL + "/api/update/versao", headers=_headers(), method="GET")
        with urllib.request.urlopen(req, timeout=15) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, OSError, json.JSONDecodeError) as exc:
        print(f"[UPDATE] Erro ao verificar versão: {exc}")
    return None


def baixar_arquivo(nome: str) -> bytes | None:
    """Baixa um arquivo de atualização do servidor."""
    try:
        req = urllib.request.Request(SERVER_URL + f"/api/update/arquivo/{nome}", headers=_headers(), method="GET")
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.read()
    except (urllib.error.URLError, OSError) as exc:
        print(f"[UPDATE] Erro ao baixar {nome}: {exc}")
    return None


def aplicar_atualizacao(info_versao: dict) -> bool:
    """Baixa e substitui arquivos se houver versão mais nova."""
    versao_atual = VERSAO
    versao_nova = info_versao.get("versao", "")
    if not versao_nova or versao_nova == versao_atual:
        return False

    print(f"[UPDATE] Nova versão disponível: {versao_nova} (atual: {versao_atual})")
    arquivos = info_versao.get("arquivos", {})
    if not arquivos:
        print("[UPDATE] Nenhum arquivo listado na versão")
        return False

    base = Path(__file__).parent
    atualizados = []

    for nome, hash_esperado in arquivos.items():
        print(f"[UPDATE] Baixando {nome}...")
        conteudo = baixar_arquivo(nome)
        if not conteudo:
            print(f"[UPDATE] Falha ao baixar {nome}")
            return False

        # Verifica hash
        import hashlib
        hash_real = "sha256:" + hashlib.sha256(conteudo).hexdigest()
        if hash_real != hash_esperado:
            print(f"[UPDATE] Hash inválido para {nome}: esperado {hash_esperado}, got {hash_real}")
            return False

        # Backup do arquivo antigo
        destino = base / nome
        if destino.exists():
            backup = base / f"{nome}.bak"
            try:
                destino.replace(backup)
            except OSError:
                pass

        # Escreve novo arquivo
        try:
            destino.write_bytes(conteudo)
            atualizados.append(nome)
            print(f"[UPDATE] {nome} atualizado")
        except OSError as exc:
            print(f"[UPDATE] Erro ao escrever {nome}: {exc}")
            return False

    if atualizados:
        print(f"[UPDATE] Atualização concluída: {', '.join(atualizados)}. Reiniciando agente...")
        return True
    return False


def checar_e_atualizar() -> bool:
    """Verifica e aplica atualização se houver. Retorna True se atualizou (precisa reiniciar)."""
    info = verificar_atualizacoes()
    if not info:
        return False
    if aplicar_atualizacao(info):
        return True
    return False


# -------------------------------------------------------------------- main --
def main() -> int:
    global SERVER_URL, TOKEN, INTERVALO

    ap = argparse.ArgumentParser(description="Agente de inventário (Windows)")
    ap.add_argument("--servidor", help="URL do servidor central")
    ap.add_argument("--token", help="Token compartilhado com o servidor")
    ap.add_argument("--intervalo", type=int, help="Segundos entre verificações (padrão 30)")
    ap.add_argument("--once", action="store_true", help="Coleta, envia e encerra")
    args = ap.parse_args()

    if args.servidor:
        SERVER_URL = args.servidor.rstrip("/")
    if args.token:
        TOKEN = args.token
    if args.intervalo:
        INTERVALO = args.intervalo

    print(f"Agente {AGENTE_ID} | servidor: {SERVER_URL}")

    dados = carregar_cache()
    if args.once or dados is None:
        print("Coletando informações do sistema (pode demorar~1 min)...")
        dados = coletar_tudo()
        salvar_cache(dados)

    if not (dados.get("limpeza") or {}).get("categorias"):
        escanear_limpeza(dados)

    resposta = api_post("/api/reportar", dados)
    print("Envio inicial:", resposta)

    # Auto-update na inicialização
    if checar_e_atualizar():
        print("[UPDATE] Agente atualizado. Saindo para reiniciar...")
        return 0

    if args.once:
        return 0

    # Contador para verificação periódica de update (a cada 6 ciclos = ~3 min com intervalo 30s)
    contador_update = 0
    while True:
        time.sleep(INTERVALO)
        tarefas = api_get(f"/api/tarefas/{AGENTE_ID}")
        if tarefas and any(tarefas.get(k) for k in ("atualizar", "escanear", "limpar")):
            processar_tarefas(dados, tarefas)
        else:
            api_post("/api/reportar", dados)  # heartbeat: atualiza last_seen

        # Verifica atualização periodicamente
        contador_update += 1
        if contador_update >= 6:  # a cada ~3 minutos
            contador_update = 0
            if checar_e_atualizar():
                print("[UPDATE] Agente atualizado no loop. Saindo para reiniciar...")
                return 0


if __name__ == "__main__":
    sys.exit(main())
