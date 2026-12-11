#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Testes rápidos da limpeza de temporários e da fila do painel.

Rodam em qualquer sistema, não apagam arquivos reais e não precisam de pip:
    python testar_limpeza.py
"""

import json
import os
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from contextlib import ExitStack
from datetime import datetime, timedelta, timezone
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest import mock

import agente as ag
import limpeza_temp as lt
import servidor as sv


def agora_iso(delta_segundos: int = 0) -> str:
    return (datetime.now(timezone.utc) + timedelta(seconds=delta_segundos)).isoformat(
        timespec="seconds"
    )


class TestModuloLimpeza(unittest.TestCase):
    def test_12_categorias_e_seguro_padrao(self):
        ids = [c["id"] for c in lt.CATEGORIAS]
        self.assertEqual(len(ids), 12, "devem existir 12 categorias")
        self.assertEqual(len(set(ids)), 12, "ids não podem se repetir")
        self.assertEqual(
            set(ids),
            {
                "temp", "update", "explorer", "crashes", "browser", "shader",
                "syslogs", "oemlogs", "prefetch", "network", "recyclebin", "fontcache",
            },
        )
        self.assertNotIn("network", lt.SELECAO_PADRAO)
        self.assertNotIn("recyclebin", lt.SELECAO_PADRAO)

    def test_scan_nao_apaga_e_dry_run_nao_apaga(self):
        with tempfile.TemporaryDirectory() as tmp:
            arquivo = Path(tmp) / "arquivo.tmp"
            arquivo.write_bytes(b"12345")

            cat = {
                "id": "fake", "nome": "Fake", "descricao": "teste",
                "risco": "baixo", "paths": [tmp],
            }
            with mock.patch.dict(lt.POR_ID, {"fake": cat}, clear=False):
                escaneado = lt.escanear()
                self.assertEqual(len(escaneado), 12)
                self.assertTrue(arquivo.exists())

                resultado = lt.executar(["fake"], dry_run=True)

            self.assertTrue(arquivo.exists(), "dry-run não pode apagar")
            self.assertEqual(resultado["categorias"], ["fake"])
            self.assertEqual(resultado["total_limpo_bytes"], 0)
            self.assertIn("dry-run", resultado["mensagem"])

    def test_so_restaura_servicos_que_estavam_rodando(self):
        chamados = []

        def cmd(comando, timeout=90):
            chamados.append(comando)
            if comando.startswith("sc query ativo"):
                return 0, "STATE              : 4 RUNNING"
            if comando.startswith("sc query parado"):
                return 0, "STATE              : 1 STOPPED"
            return 0, ""

        cat = {
            "id": "fake", "nome": "Fake", "servicos": ["ativo", "parado"],
            "paths": [],
        }
        with ExitStack() as pilha:
            pilha.enter_context(mock.patch.object(lt.os, "name", "nt"))
            pilha.enter_context(mock.patch.object(lt, "eh_admin", return_value=True))
            pilha.enter_context(mock.patch.object(lt, "rodar_comando", side_effect=cmd))
            pilha.enter_context(mock.patch.object(lt, "tamanho_categoria", return_value=0))
            pilha.enter_context(mock.patch.object(lt, "processo_rodando", return_value=False))
            pilha.enter_context(mock.patch.dict(lt.POR_ID, {"fake": cat}, clear=False))
            resultado = lt.executar(["fake"], dry_run=False)

        self.assertTrue(resultado["sucesso"])
        self.assertIn("net stop ativo /y", chamados)
        self.assertNotIn("net stop parado /y", chamados)
        self.assertIn("net start ativo", chamados)
        self.assertNotIn("net start parado", chamados)

    def test_erro_de_comando_e_registrado(self):
        cat = {
            "id": "fake", "nome": "Fake", "paths": [],
            "comandos": ["comando-que-falha"],
        }

        def cmd(comando, timeout=90):
            return (1, "falhou") if comando == "comando-que-falha" else (0, "")

        with ExitStack() as pilha:
            pilha.enter_context(mock.patch.object(lt, "eh_admin", return_value=True))
            pilha.enter_context(mock.patch.object(lt, "rodar_comando", side_effect=cmd))
            pilha.enter_context(mock.patch.object(lt, "tamanho_categoria", return_value=0))
            pilha.enter_context(mock.patch.dict(lt.POR_ID, {"fake": cat}, clear=False))
            resultado = lt.executar(["fake"], dry_run=False)

        self.assertFalse(resultado["sucesso"])
        self.assertIn("falhou", resultado["mensagem"])

    def test_aviso_de_winsock_e_lixeira(self):
        with ExitStack() as pilha:
            pilha.enter_context(mock.patch.object(lt, "eh_admin", return_value=True))
            pilha.enter_context(mock.patch.object(lt, "rodar_comando", return_value=(0, "")))
            pilha.enter_context(mock.patch.object(lt, "tamanho_categoria", return_value=0))
            resultado = lt.executar(["network", "recyclebin"], dry_run=False)

        self.assertIn("reinício", resultado["mensagem"])
        self.assertIn("permanentemente", resultado["mensagem"])


class TestIntegracaoAgente(unittest.TestCase):
    def test_tarefa_de_limpeza_executa_e_reporta(self):
        dados = {
            "limpeza": {
                "categorias": [{"id": "temp"}],
                "ultima_execucao": None,
            }
        }
        resultado = {
            "iniciada_em": agora_iso(), "finalizada_em": agora_iso(),
            "sucesso": True, "mensagem": "Limpeza concluída", "resultados": [],
            "total_limpo_bytes": 10, "categorias": ["temp"], "dry_run": False,
        }
        with ExitStack() as pilha:
            executar = pilha.enter_context(
                mock.patch.object(ag.limpeza_temp, "executar", return_value=resultado)
            )
            post = pilha.enter_context(mock.patch.object(ag, "api_post"))
            pilha.enter_context(mock.patch.object(ag, "salvar_cache"))
            scan = pilha.enter_context(mock.patch.object(ag, "escanear_limpeza"))
            pilha.enter_context(mock.patch.object(ag, "coletar_tudo"))

            ag.processar_tarefas(dados, {"limpar": ["temp"]})

        executar.assert_called_once_with(["temp"], dry_run=(os.name != "nt"))
        scan.assert_called_once_with(dados)
        self.assertEqual(dados["limpeza"]["ultima_execucao"], resultado)
        self.assertEqual(post.call_count, 2)
        self.assertTrue(all(c.args[0] == "/api/reportar" for c in post.call_args_list))


class TestFilaDoPainel(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.estado_anterior = sv.ESTADO
        cls.senha_anterior = sv.SENHA_LIMPEZA
        sv.ESTADO = {}
        sv.SENHA_LIMPEZA = ""

        cls.tmp = tempfile.TemporaryDirectory()
        cls.estado_file = Path(cls.tmp.name) / "estado.json"

        class HandlerTeste(sv.Handler):
            estado_file = cls.estado_file
            token = "token-teste"

            def log_message(self, fmt, *args):
                pass

        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), HandlerTeste)
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()
        cls.base = f"http://127.0.0.1:{cls.httpd.server_address[1]}"

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()
        cls.thread.join(timeout=2)
        sv.ESTADO = cls.estado_anterior
        sv.SENHA_LIMPEZA = cls.senha_anterior
        cls.tmp.cleanup()

    def request(self, caminho, dados=None, token=True):
        headers = {"Content-Type": "application/json"}
        if token:
            headers["X-Agent-Token"] = "token-teste"
        req = urllib.request.Request(
            self.base + caminho,
            data=None,
            headers=headers,
            method="GET" if dados is None else "POST",
        )
        if dados is not None:
            req.data = json.dumps(dados).encode("utf-8")
        try:
            with urllib.request.urlopen(req, timeout=5) as resp:
                return resp.status, resp.read().decode("utf-8")
        except urllib.error.HTTPError as exc:
            exc.close()
            raise

    def post(self, caminho, dados, token=True):
        return self.request(caminho, dados, token)

    def get(self, caminho, token=True):
        return self.request(caminho, None, token)

    def relatorio(self, scan_em=None, exec_em=None):
        limpeza = {
            "categorias": [
                {
                    "id": "temp", "nome": "Arquivos temporários",
                    "descricao": "%TEMP%", "risco": "baixo",
                    "tamanho_bytes": 10, "erro": "",
                }
            ],
            "escaneado_em": scan_em or agora_iso(),
            "ultima_execucao": (
                {
                    "iniciada_em": exec_em or agora_iso(),
                    "sucesso": True,
                    "mensagem": "Limpeza concluída",
                    "resultados": [],
                    "total_limpo_bytes": 10,
                    "categorias": ["temp"],
                    "dry_run": False,
                }
                if exec_em is not None else None
            ),
        }
        return {
            "agente_id": "pc-teste",
            "hostname": "PC-TESTE",
            "coletado_em": agora_iso(),
            "limpeza": limpeza,
        }

    def tarefas(self):
        _, corpo = self.get("/api/tarefas/pc-teste")
        return json.loads(corpo)

    def test_fluxo_scan_e_limpeza_pelo_painel(self):
        self.post("/api/reportar", self.relatorio())
        self.assertEqual(self.tarefas(), {"atualizar": False, "escanear": False, "limpar": []})

        self.post("/api/limpeza/escanear/pc-teste", {})
        self.assertTrue(self.tarefas()["escanear"])

        # Relatório com scan mais recente cancela a pendência.
        self.post("/api/reportar", self.relatorio(scan_em=agora_iso()))
        self.assertFalse(self.tarefas()["escanear"])

        self.post("/api/limpeza/limpar/pc-teste", {"categorias": ["temp", "network"]})
        self.assertEqual(self.tarefas()["limpar"], ["temp", "network"])

        # Categoria inventada não pode chegar ao agente.
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            self.post("/api/limpeza/limpar/pc-teste", {"categorias": ["rm-rf"]})
        self.assertEqual(ctx.exception.code, 400)
        self.assertEqual(self.tarefas()["limpar"], ["temp", "network"])

        # Resultado da limpeza cancela a pendência.
        self.post("/api/reportar", self.relatorio(exec_em=agora_iso()))
        self.assertEqual(self.tarefas()["limpar"], [])

        codigo, html = self.get("/limpeza/pc-teste", token=False)
        self.assertEqual(codigo, 200)
        self.assertIn("Temporários", html)
        self.assertIn('name="categoria" value="temp"', html)


if __name__ == "__main__":
    unittest.main(verbosity=2)
