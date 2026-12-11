#!/usr/bin/env python3
"""Teste real de ponta a ponta contra o servidor Mr.Support implantado.

Não imprime tokens nem senhas. Cria apenas dados claramente marcados como teste;
a remoção é feita em seguida por SQL (ver docs/RELATORIO_IMPLANTACAO.md).
"""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import httpx

BASE_HTTP = "http://192.168.88.253:8081"
BASE_HTTPS = "https://192.168.88.253:8443"
HOSTNAME = "MRSUPPORT-TESTE-E2E"
CLIENTE = "Cliente Teste E2E (remover)"

SECRETS = Path(__file__).with_name("secrets.local.env")
valores: dict[str, str] = {}
for linha in SECRETS.read_text().splitlines():
    if "=" in linha:
        chave, valor = linha.split("=", 1)
        valores[chave] = valor

resultados: list[tuple[str, bool, str]] = []
cliente_id: int | None = None


def verificar(nome: str, condicao: bool, detalhe: str = "") -> None:
    resultados.append((nome, bool(condicao), detalhe))
    print(f"{'PASS' if condicao else 'FAIL'}  {nome}" + (f"  [{detalhe}]" if detalhe else ""))


def payload_ingest() -> dict:
    agora = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    return {
        "schema_version": "1.0",
        "coletado_em": agora,
        "agente": {"versao": "1.0.0-e2e", "hostname": HOSTNAME},
        "sistema": {
            "hostname": HOSTNAME,
            "nome_amigavel": "Computador de teste E2E",
            "fabricante": "Fabricante Teste",
            "modelo": "Modelo Teste",
            "serial": "SN-E2E-0001",
            "sistema_operacional": "Windows 11 Pro",
            "versao": "10.0",
            "build": "22631",
            "arquitetura": "64-bit",
            "dominio": "TESTE.local",
            "uptime_segundos": 180,
        },
        "cpu": {"modelo": "CPU Teste", "nucleos": 4, "threads": 8, "utilizacao_percent": 96.5},
        "memoria": {
            "total_bytes": 8 * 1024**3,
            "utilizada_bytes": 7 * 1024**3,
            "livre_bytes": 1 * 1024**3,
            "percentual_utilizada": 87.5,
        },
        "volumes": [
            {
                "unidade": "C:",
                "nome_volume": "Sistema",
                "sistema_arquivos": "NTFS",
                "capacidade_bytes": 100 * 1024**3,
                "espaco_livre_bytes": 3 * 1024**3,
                "percentual_livre": 3.0,
                "falha_leitura": False,
            }
        ],
        "rede": {
            "ip": "192.168.88.199",
            "mac": "00:11:22:33:44:E2",
            "dns": ["1.1.1.1"],
            "gateway": "192.168.88.1",
            "dhcp": True,
            "interfaces": [{"nome": "Ethernet", "status": "up", "velocidade_mbps": 1000}],
        },
        "servicos": [
            {
                "nome": "WinDefend",
                "nome_amigavel": "Windows Defender Antivirus Service",
                "estado": "stopped",
                "tipo_inicializacao": "Automatic",
                "critico": True,
            }
        ],
        "defender": {
            "antivirus_enabled": False,
            "real_time_enabled": False,
            "assinaturas_atualizadas": True,
        },
        "eventos": [
            {
                "log": "System",
                "origem": "EventLog",
                "event_id": 6008,
                "nivel": "error",
                "mensagem": "Desligamento inesperado (teste E2E)",
                "timestamp": agora,
            }
        ],
        "processos": [],
        "dados_adicionais": {"origem": "e2e", "remover": True},
    }


def main() -> int:
    global cliente_id

    with httpx.Client(base_url=BASE_HTTP, timeout=30.0) as api:
        r = api.get("/health")
        verificar("health da API", r.status_code == 200 and r.json().get("status") == "ok")

        r = api.post(
            "/api/v1/auth/login",
            json={"login": "admin", "senha": valores["ADMIN_SENHA"]},
        )
        verificar("login administrativo", r.status_code == 200, f"HTTP {r.status_code}")
        if r.status_code != 200:
            return 1
        token = r.json()["access_token"]
        auth = {"Authorization": f"Bearer {token}"}

        r = api.get("/api/v1/auth/me", headers=auth)
        verificar(
            "sessão autenticada",
            r.status_code == 200 and r.json().get("login") == "admin",
            f"perfil={r.json().get('perfil') if r.status_code == 200 else '-'}",
        )

        r = api.post(
            "/api/v1/auth/login",
            json={"login": "admin", "senha": "SenhaErrada@123"},
        )
        verificar(
            "senha incorreta não autentica",
            r.status_code == 401 and "token" not in r.text.lower(),
            f"HTTP {r.status_code}",
        )

        r = api.post("/api/v1/clientes", json={"nome": CLIENTE}, headers=auth)
        if r.status_code == 409:
            # Rodagem anterior sem limpeza: reaproveita o cliente de teste existente.
            lista = api.get("/api/v1/clientes", headers=auth)
            existente = next(
                (c for c in lista.json().get("itens", []) if c.get("nome") == CLIENTE),
                None,
            )
            cliente_id = existente["id"] if existente else None
            verificar(
                "cadastro de cliente de teste (reaproveitado)",
                cliente_id is not None,
                f"HTTP 409, id={cliente_id}",
            )
        else:
            verificar("cadastro de cliente de teste", r.status_code == 201, f"HTTP {r.status_code}")
            if r.status_code == 201:
                cliente_id = r.json()["id"]
        if cliente_id is None:
            return 1

        r = api.post(
            "/api/v1/admin/install-tokens",
            json={
                "cliente_id": cliente_id,
                "descricao": "Token E2E (remover)",
                "validade_horas": 1,
            },
            headers=auth,
        )
        verificar(
            "geração de token de instalação",
            r.status_code == 201 and r.json()["token"].startswith("msi_"),
            f"HTTP {r.status_code}",
        )
        if r.status_code != 201:
            return 1
        install_token = r.json()["token"]

        r = api.post(
            "/api/v1/agent/enroll",
            json={
                "sistema": {
                    "hostname": HOSTNAME,
                    "fabricante": "Fabricante Teste",
                    "modelo": "Modelo Teste",
                    "serial": "SN-E2E-0001",
                    "sistema_operacional": "Windows 11 Pro",
                },
                "agente": {"versao": "1.0.0-e2e"},
            },
            headers={"X-MrSupport-Install-Token": install_token},
        )
        verificar(
            "enroll do agente",
            r.status_code == 200 and r.json()["token"].startswith("msa_"),
            f"HTTP {r.status_code}",
        )
        if r.status_code != 200:
            return 1
        agente_token = r.json()["token"]

        r = api.post(
            "/api/v1/agent/ingest",
            json=payload_ingest(),
            headers={"X-MrSupport-Token": install_token},
        )
        verificar(
            "token de instalação não serve para ingest",
            r.status_code == 401,
            f"HTTP {r.status_code}",
        )

        r = api.post(
            "/api/v1/agent/ingest",
            json=payload_ingest(),
            headers={"X-MrSupport-Token": agente_token},
        )
        alertas_criados = r.json().get("alertas_criados") if r.status_code == 200 else None
        r_alt = api.get("/api/v1/alertas", headers=auth)
        total_alertas = r_alt.json().get("total", 0) if r_alt.status_code == 200 else 0
        # Em rodagem repetida a deduplicação impede novos alertas; nesse caso
        # basta existirem alertas abertos de rodagens anteriores.
        verificar(
            "ingest real com anomalias",
            r.status_code == 200 and ((alertas_criados or 0) >= 3 or total_alertas >= 3),
            f"HTTP {r.status_code}, criados={alertas_criados}, total={total_alertas}",
        )
        if r.status_code != 200:
            return 1

        r = api.post(
            "/api/v1/agent/ingest",
            json=payload_ingest(),
            headers={"X-MrSupport-Token": "msa_token_invalido_zzz"},
        )
        verificar(
            "token de agente inválido rejeitado",
            r.status_code == 401,
            f"HTTP {r.status_code}",
        )

        r = api.get("/api/v1/dashboard/resumo", headers=auth)
        resumo = r.json() if r.status_code == 200 else {}
        verificar(
            "dashboard reflete a coleta",
            r.status_code == 200
            and resumo.get("total_computadores", 0) >= 1
            and resumo.get("alertas_abertos", 0) >= 3
            and resumo.get("cpu_media") is not None,
            f"computadores={resumo.get('total_computadores')}, alertas={resumo.get('alertas_abertos')}",
        )

        r = api.get(
            "/api/v1/dashboard/series?horas=24&metrica=cpu", headers=auth
        )
        verificar(
            "série temporal de CPU",
            r.status_code == 200 and len(r.json().get("pontos", [])) >= 1,
            f"pontos={len(r.json().get('pontos', [])) if r.status_code == 200 else '-'}",
        )

        r = api.get("/api/v1/alertas", headers=auth)
        codigos = {item["codigo"] for item in r.json().get("itens", [])} if r.status_code == 200 else set()
        esperados = {
            "DISCO_CRITICO",
            "SERVICO_CRITICO_PARADO",
            "DEFENDER_DESATIVADO",
            "REINICIO_INESPERADO",
        }
        verificar(
            "diagnóstico por regras gerou alertas",
            esperados.issubset(codigos),
            f"{sorted(codigos)}",
        )

        r = api.get("/api/v1/alertas/resumo", headers=auth)
        verificar(
            "resumo de alertas",
            r.status_code == 200 and r.json().get("criticos", 0) >= 1,
            f"criticos={r.json().get('criticos') if r.status_code == 200 else '-'}",
        )

        r = api.get("/api/v1/computadores", headers=auth)
        itens = r.json().get("itens", []) if r.status_code == 200 else []
        encontrado = next((i for i in itens if i.get("hostname") == HOSTNAME), None)
        verificar(
            "computador visível na listagem",
            encontrado is not None,
            f"status={encontrado.get('status') if encontrado else '-'}",
        )

        if encontrado:
            computador_id = encontrado["id"]
            r = api.get(f"/api/v1/computadores/{computador_id}", headers=auth)
            detalhe = r.json() if r.status_code == 200 else {}
            r_al = api.get(f"/api/v1/computadores/{computador_id}/alertas", headers=auth)
            alertas_pc = r_al.json().get("itens", []) if r_al.status_code == 200 else []
            verificar(
                "detalhe do computador com coleta e alertas",
                r.status_code == 200
                and detalhe.get("ultima_coleta") is not None
                and len(alertas_pc) >= 3,
                f"alertas={len(alertas_pc)}, coletas={detalhe.get('total_coletas')}",
            )

            r = api.get(
                f"/api/v1/computadores/{computador_id}/metricas?horas=2", headers=auth
            )
            verificar("métricas do computador", r.status_code == 200, f"HTTP {r.status_code}")

            r = api.patch(
                f"/api/v1/computadores/{computador_id}",
                json={"nome_amigavel": "Validado por E2E"},
                headers=auth,
            )
            verificar(
                "edição do computador",
                r.status_code == 200 and r.json().get("nome_amigavel") == "Validado por E2E",
                f"HTTP {r.status_code}",
            )

            r_al = api.get(f"/api/v1/computadores/{computador_id}/alertas", headers=auth)
            primeiro = r_al.json().get("itens", [])[0]
            r = api.patch(
                f"/api/v1/alertas/{primeiro['id']}",
                json={"status": "em_analise", "responsavel": "Técnico E2E"},
                headers={**auth, "X-MrSupport-CSRF": "1"},
            )
            verificar(
                "mudança de status de alerta",
                r.status_code == 200 and r.json().get("status") == "em_analise",
                f"HTTP {r.status_code}",
            )

        r = api.get("/api/v1/inventario/resumo", headers=auth)
        verificar(
            "resumo de inventário",
            r.status_code == 200,
            f"HTTP {r.status_code}",
        )

        r = api.get("/api/v1/configuracoes", headers=auth)
        valores_api = r.json().get("valores", {}) if r.status_code == 200 else {}
        verificar(
            "configurações persistidas",
            r.status_code == 200 and valores_api.get("online_minutos") == 10,
            f"online_minutos={valores_api.get('online_minutos')}",
        )

        r = api.get("/api/v1/admin/auditoria", headers=auth)
        auditoria = r.json().get("itens", []) if r.status_code == 200 else []
        acoes = {item.get("acao") for item in auditoria}
        verificar(
            "auditoria registrou operações",
            {"AGENTE_CADASTRADO", "TOKEN_INSTALACAO_GERADO"}.issubset(acoes),
            f"total={len(auditoria)}",
        )

        r = api.get("/api/v1/admin/agentes", headers=auth)
        agentes = r.json().get("itens", []) if r.status_code == 200 else []
        verificar(
            "listagem de agentes sem expor token",
            r.status_code == 200 and all("token" not in item for item in agentes),
        )

        r = api.get("/api/v1/admin/usuarios", headers=auth)
        verificar("listagem de usuários", r.status_code == 200, f"HTTP {r.status_code}")

        # Demais endpoints usados pelas telas do painel (nenhum pode ser fachada).
        if encontrado:
            computador_id = encontrado["id"]
            for rota in ("coletas", "eventos", "processos", "servicos"):
                r = api.get(
                    f"/api/v1/computadores/{computador_id}/{rota}", headers=auth
                )
                verificar(
                    f"endpoint /computadores/{{id}}/{rota}",
                    r.status_code == 200 and "itens" in r.json(),
                    f"HTTP {r.status_code}, itens={len(r.json().get('itens', [])) if r.status_code == 200 else '-'}",
                )

        r = api.patch(
            "/api/v1/configuracoes",
            json={"valores": {"intervalo_coleta_segundos": 300}},
            headers={**auth, "X-MrSupport-CSRF": "1"},
        )
        verificar(
            "alteração de configuração",
            r.status_code == 200 and "alteradas" in r.json(),
            f"HTTP {r.status_code}",
        )

        r = api.post(
            "/api/v1/admin/usuarios",
            json={
                "nome": "Usuário Teste E2E",
                "login": "e2e_temp",
                "senha": "Tmp@Segura2026!",
                "perfil": "visualizador",
            },
            headers={**auth, "X-MrSupport-CSRF": "1"},
        )
        if r.status_code == 409:
            # Rodagem anterior: reaproveita o usuário de teste já existente.
            rlista = api.get("/api/v1/admin/usuarios", headers=auth)
            existente_u = next(
                (u for u in rlista.json().get("itens", []) if u.get("login") == "e2e_temp"),
                None,
            )
            usuario_id = existente_u["id"] if existente_u else None
            verificar(
                "criação de usuário (reaproveitado)",
                usuario_id is not None,
                f"HTTP 409, id={usuario_id}",
            )
        else:
            verificar(
                "criação de usuário (sem devolver senha)",
                r.status_code == 201 and "senha" not in r.text and "hash" not in r.text,
                f"HTTP {r.status_code}",
            )
            usuario_id = r.json()["id"] if r.status_code == 201 else None
            if usuario_id is not None:
                r_dup = api.post(
                    "/api/v1/admin/usuarios",
                    json={
                        "nome": "Usuário Teste E2E",
                        "login": "e2e_temp",
                        "senha": "Tmp@Segura2026!",
                        "perfil": "visualizador",
                    },
                    headers={**auth, "X-MrSupport-CSRF": "1"},
                )
                verificar(
                    "duplicidade de login bloqueada",
                    r_dup.status_code == 409,
                    f"HTTP {r_dup.status_code}",
                )
        if usuario_id is not None:
            r = api.patch(
                f"/api/v1/admin/usuarios/{usuario_id}",
                json={"ativo": False},
                headers={**auth, "X-MrSupport-CSRF": "1"},
            )
            verificar(
                "desativação de usuário",
                r.status_code == 200 and r.json().get("ativo") is False,
                f"HTTP {r.status_code}",
            )

        r = api.post(
            "/api/v1/auth/login",
            json={"login": "e2e_temp", "senha": "Tmp@Segura2026!"},
        )
        verificar(
            "usuário desativado não autentica",
            r.status_code in (401, 403),
            f"HTTP {r.status_code}",
        )

        # Token de instalação revogado não pode ser reutilizado.
        r = api.post(
            "/api/v1/admin/install-tokens",
            json={"descricao": "Token E2E revogado (remover)", "validade_horas": 1},
            headers={**auth, "X-MrSupport-CSRF": "1"},
        )
        if r.status_code == 201:
            token_para_revogar = r.json()["token"]
            token_id = r.json()["id"]
            r = api.post(
                f"/api/v1/admin/install-tokens/{token_id}/revogar",
                headers={**auth, "X-MrSupport-CSRF": "1"},
            )
            verificar("revogação de token de instalação", r.status_code == 200, f"HTTP {r.status_code}")
            r = api.post(
                "/api/v1/agent/enroll",
                json={
                    "sistema": {"hostname": "MAQUINA-BLOQUEADA", "serial": "SN-BLOQ"},
                    "agente": {"versao": "1.0.0"},
                },
                headers={"X-MrSupport-Install-Token": token_para_revogar},
            )
            verificar(
                "token revogado não faz enroll",
                r.status_code == 401,
                f"HTTP {r.status_code}",
            )

        r = api.post("/api/v1/auth/logout", headers={**auth, "X-MrSupport-CSRF": "1"})
        verificar("logout", r.status_code == 200, f"HTTP {r.status_code}")
        r = api.get("/api/v1/auth/me", headers=auth)
        verificar(
            "sessão encerrada após logout",
            r.status_code == 401,
            f"HTTP {r.status_code}",
        )

        # Reautentica para os testes finais via proxy.
        r = api.post(
            "/api/v1/auth/login",
            json={"login": "admin", "senha": valores["ADMIN_SENHA"]},
        )
        token = r.json()["access_token"]
        auth = {"Authorization": f"Bearer {token}"}

        # Proteções: CSRF e payload grande.
        r = api.post("/api/v1/clientes", json={"nome": "Sem CSRF"})
        verificar(
            "mutação com cookie exige CSRF",
            r.status_code == 403 and "CSRF" in r.json().get("detail", ""),
            f"HTTP {r.status_code}",
        )
        r = api.post(
            "/api/v1/agent/ingest",
            content=b"x" * (3 * 1024 * 1024),
            headers={
                "X-MrSupport-Token": agente_token,
                "Content-Type": "application/json",
            },
        )
        verificar(
            "payload acima do limite bloqueado",
            r.status_code == 413,
            f"HTTP {r.status_code}",
        )

    with httpx.Client(timeout=30.0, verify=False) as web:
        r = web.get(f"{BASE_HTTP}/")
        verificar(
            "painel React servido (HTTP)",
            r.status_code == 200 and 'id="root"' in r.text,
            f"HTTP {r.status_code}",
        )
        r = web.get(f"{BASE_HTTPS}/")
        verificar(
            "painel React servido (HTTPS autoassinado)",
            r.status_code == 200,
            f"HTTP {r.status_code}",
        )
        r = web.get(f"{BASE_HTTPS}/computadores")
        verificar(
            "rota SPA com fallback",
            r.status_code == 200 and 'id="root"' in r.text,
            f"HTTP {r.status_code}",
        )
        r = web.get(f"{BASE_HTTP}/api/v1/dashboard/resumo")
        verificar(
            "API protegida exige autenticação",
            r.status_code in (401, 403),
            f"HTTP {r.status_code}",
        )
        r = web.get(f"{BASE_HTTPS}/health")
        verificar(
            "health exposto pelo proxy HTTPS",
            r.status_code == 200 and r.json().get("status") == "ok",
        )
        hdrs = r.headers
        verificar(
            "headers de segurança no proxy (sem duplicidade)",
            "DENY" == (hdrs.get("X-Frame-Options") or "").strip()
            and "nosniff" in (hdrs.get("X-Content-Type-Options") or ""),
            f"x-frame-options={hdrs.get('X-Frame-Options')!r}",
        )

    resumo_final = {
        "hostname_teste": HOSTNAME,
        "cliente_id": cliente_id,
        "total_verificacoes": len(resultados),
        "aprovadas": sum(1 for _, ok, _ in resultados if ok),
        "falhas": [nome for nome, ok, _ in resultados if not ok],
    }
    print(json.dumps(resumo_final, ensure_ascii=False))
    return 0 if all(ok for _, ok, _ in resultados) else 1


if __name__ == "__main__":
    sys.exit(main())
