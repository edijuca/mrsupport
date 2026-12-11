"""Motor de diagnóstico — camada pura, separada da API e do banco.

Recebe o payload validado, a coleta anterior, o histórico recente, as regras
configuráveis e os limites. Não executa nenhuma ação corretiva.
"""

from __future__ import annotations

import ipaddress
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any

from app.schemas.agent import PayloadIngest


@dataclass
class Diagnostico:
    codigo: str
    categoria: str
    severidade: str
    titulo: str
    descricao: str
    evidencias: dict[str, Any] = field(default_factory=dict)
    causa_provavel: str = ""
    recomendacao: str = ""
    chave_dedup: str = ""

    def para_dict(self) -> dict[str, Any]:
        return {
            "codigo": self.codigo,
            "categoria": self.categoria,
            "severidade": self.severidade,
            "titulo": self.titulo,
            "descricao": self.descricao,
            "evidencias": self.evidencias,
            "causa_provavel": self.causa_provavel,
            "recomendacao": self.recomendacao,
            "chave_dedup": self.chave_dedup,
        }


PADRAO_REGRAS: dict[str, dict[str, Any]] = {
    "DISCO_CRITICO": {
        "categoria": "Armazenamento",
        "severidade": "critico",
        "titulo": "Espaço crítico no disco",
        "descricao": "O volume {unidade} possui apenas {pct:.1f}% de espaço livre.",
        "causa": "Crescimento de logs, arquivos temporários, atualizações ou dados de aplicativos.",
        "recomendacao": "Verificar imediatamente o consumo do volume, identificar diretórios grandes e avaliar limpeza controlada ou ampliação.",
    },
    "DISCO_BAIXO": {
        "categoria": "Armazenamento",
        "severidade": "critico",
        "titulo": "Espaço insuficiente no disco",
        "descricao": "O volume {unidade} possui menos de 10% de espaço livre ({pct:.1f}%).",
        "causa": "Arquivos temporários, aplicativos armazenando dados ou logs excessivos.",
        "recomendacao": "Analisar os diretórios que mais ocupam espaço e avaliar uma limpeza controlada.",
    },
    "DISCO_ATENCAO": {
        "categoria": "Armazenamento",
        "severidade": "atencao",
        "titulo": "Disco com pouco espaço livre",
        "descricao": "O volume {unidade} possui {pct:.1f}% de espaço livre.",
        "causa": "Crescimento gradual de dados ou aplicativos.",
        "recomendacao": "Acompanhar a tendência de consumo e planejar limpeza ou ampliação.",
    },
    "DISCO_REDUCAO_ANORMAL": {
        "categoria": "Armazenamento",
        "severidade": "atencao",
        "titulo": "Redução anormal de espaço livre",
        "descricao": "O volume {unidade} perdeu {delta:.1f} pontos percentuais de espaço livre desde a coleta anterior.",
        "causa": "Cópia de arquivos, atualizações, logs ou aplicativos gravando dados.",
        "recomendacao": "Investigar arquivos criados recentemente e processos com escrita intensiva em disco.",
    },
    "DISCO_FALHA_LEITURA": {
        "categoria": "Armazenamento",
        "severidade": "atencao",
        "titulo": "Falha ao ler inventário de disco",
        "descricao": "Não foi possível ler corretamente as informações do volume {unidade}.",
        "causa": "Falha de comunicação com o armazenamento ou permissões insuficientes do agente.",
        "recomendacao": "Verificar o estado do disco, eventos do sistema e a execução do agente como SYSTEM.",
    },
    "MEMORIA_CRITICA": {
        "categoria": "Memória",
        "severidade": "critico",
        "titulo": "Consumo crítico de memória RAM",
        "descricao": "A memória RAM está em {pct:.1f}% de utilização.",
        "causa": "Aplicativos com vazamento de memória ou carga de trabalho acima da capacidade.",
        "recomendacao": "Identificar os processos com maior consumo, avaliar fechamento de aplicativos e considerar ampliação de memória.",
    },
    "MEMORIA_ALTA": {
        "categoria": "Memória",
        "severidade": "atencao",
        "titulo": "Consumo elevado de memória RAM",
        "descricao": "A memória RAM está em {pct:.1f}% de utilização.",
        "causa": "Aplicativos com consumo crescente ou diversos processos em segundo plano.",
        "recomendacao": "Acompanhar os processos listados e verificar crescimento nas próximas coletas.",
    },
    "MEMORIA_TENDENCIA": {
        "categoria": "Memória",
        "severidade": "atencao",
        "titulo": "Tendência de consumo elevado de memória",
        "descricao": "A memória permanece acima de 85% nas últimas {n} coletas.",
        "causa": "Vazamento de memória ou aumento permanente da carga de trabalho.",
        "recomendacao": "Comparar o consumo atual com a linha de base e investigar processos com crescimento contínuo.",
    },
    "CPU_CRITICO": {
        "categoria": "Processador",
        "severidade": "critico",
        "titulo": "Consumo crítico de CPU",
        "descricao": "A CPU está em {pct:.1f}% por {n} coletas consecutivas.",
        "causa": "Processo em loop, compilação, indexação ou atividade intensa de aplicativo.",
        "recomendacao": "Identificar o processo responsável e avaliar sua prioridade e necessidade.",
    },
    "CPU_ALTO": {
        "categoria": "Processador",
        "severidade": "atencao",
        "titulo": "Consumo elevado de CPU",
        "descricao": "A CPU está acima de 90% por {n} coletas consecutivas.",
        "causa": "Carga de trabalho elevada ou processos em segundo plano.",
        "recomendacao": "Acompanhar a tendência e correlacionar com os eventos do Windows.",
    },
    "EVENTO_CRITICO": {
        "categoria": "Windows",
        "severidade": "critico",
        "titulo": "Eventos críticos do Windows",
        "descricao": "Foram coletados {n} eventos de erro ou críticos nos logs do Windows.",
        "causa": "Falhas de aplicativos, serviços ou componentes do sistema.",
        "recomendacao": "Consultar os eventos detalhados na página do computador e correlacionar com a data de início do problema.",
    },
    "EVENTO_RECORRENTE": {
        "categoria": "Windows",
        "severidade": "atencao",
        "titulo": "Erro recorrente do Windows",
        "descricao": "O evento {log}/{event_id} repetiu-se {n} vezes.",
        "causa": "Falha persistente de um aplicativo ou componente do sistema.",
        "recomendacao": "Analisar a mensagem do evento e verificar atualizações ou configurações do componente afetado.",
    },
    "REINICIO_INESPERADO": {
        "categoria": "Windows",
        "severidade": "atencao",
        "titulo": "Reinicialização inesperada detectada",
        "descricao": "Foi registrado o evento 6008 (desligamento inesperado) no log do sistema.",
        "causa": "Falha de energia, travamento do sistema ou desligamento forçado.",
        "recomendacao": "Verificar eventos anteriores ao reinício, estado de energia e logs de hardware.",
    },
    "SERVICO_CRITICO_PARADO": {
        "categoria": "Serviços",
        "severidade": "critico",
        "titulo": "Serviço essencial parado",
        "descricao": "O serviço {nome} ({nome_amigavel}) está parado com inicialização automática.",
        "causa": "Falha de inicialização, dependência indisponível ou alteração de configuração.",
        "recomendacao": "Verificar por que o serviço não iniciou, observar eventos relacionados e validar dependências.",
    },
    "REDE_IP_AUSENTE": {
        "categoria": "Rede",
        "severidade": "atencao",
        "titulo": "Endereço IP inválido ou ausente",
        "descricao": "Não foi possível identificar um endereço IP válido na coleta.",
        "causa": "Interface desconectada, DHCP sem resposta ou configuração incorreta.",
        "recomendacao": "Verificar conectividade física, estado das interfaces e configuração de rede.",
    },
    "REDE_SEM_GATEWAY": {
        "categoria": "Rede",
        "severidade": "atencao",
        "titulo": "Gateway padrão ausente",
        "descricao": "O computador não informou gateway padrão.",
        "causa": "Configuração de rede incompleta ou rota padrão removida.",
        "recomendacao": "Validar a configuração de rede e a rota padrão.",
    },
    "REDE_MUDANCA_IP": {
        "categoria": "Rede",
        "severidade": "info",
        "titulo": "Mudança de endereço IP",
        "descricao": "O endereço IP mudou de {anterior} para {atual}.",
        "causa": "Renovação de DHCP, troca de rede ou alteração manual.",
        "recomendacao": "Confirmar se a mudança foi esperada; se não, investigar o motivo.",
    },
    "DEFENDER_DESATIVADO": {
        "categoria": "Segurança",
        "severidade": "critico",
        "titulo": "Antivírus desativado",
        "descricao": "O Microsoft Defender está desativado.",
        "causa": "Desativação manual, política de segurança ou conflito com outro antivírus.",
        "recomendacao": "Verificar a proteção do endpoint e confirmar com o responsável de segurança antes de qualquer alteração.",
    },
    "DEFENDER_TEMPO_REAL_DESATIVADO": {
        "categoria": "Segurança",
        "severidade": "critico",
        "titulo": "Proteção em tempo real desativada",
        "descricao": "A proteção em tempo real do Microsoft Defender está desativada.",
        "causa": "Configuração de política ou desativação manual.",
        "recomendacao": "Verificar a política de segurança e a situação do antivírus.",
    },
    "DEFENDER_ASSINATURAS_DESATUALIZADAS": {
        "categoria": "Segurança",
        "severidade": "atencao",
        "titulo": "Assinaturas do antivírus desatualizadas",
        "descricao": "As assinaturas do Microsoft Defender não estão atualizadas.",
        "causa": "Falha de conexão com o serviço de atualização ou atualização pendente.",
        "recomendacao": "Verificar conectividade e o estado das atualizações de segurança.",
    },
    "TEMPORARIOS_GRANDES": {
        "categoria": "Armazenamento",
        "severidade": "atencao",
        "titulo": "Grande volume de arquivos temporários",
        "descricao": "Os diretórios temporários informados ocupam {gib:.1f} GiB.",
        "causa": "Arquivos deixados por aplicativos, instalações ou atualizações.",
        "recomendacao": "Analisar os diretórios listados antes de qualquer limpeza; não remover arquivos automaticamente.",
    },
}


def _obter_regra(
    codigo: str, regras: dict[str, Any], config: dict[str, Any]
) -> dict[str, Any] | None:
    base = dict(PADRAO_REGRAS.get(codigo, {}))
    regra = regras.get(codigo)
    if regra is not None:
        if not getattr(regra, "ativa", True):
            return None
        if getattr(regra, "titulo", None):
            base["titulo"] = regra.titulo
        if getattr(regra, "descricao_template", None):
            base["descricao"] = regra.descricao_template
        if getattr(regra, "severidade", None):
            base["severidade"] = regra.severidade
        if getattr(regra, "causa_provavel", None):
            base["causa"] = regra.causa_provavel
        if getattr(regra, "recomendacao", None):
            base["recomendacao"] = regra.recomendacao
        params = getattr(regra, "parametros", None) or {}
    else:
        params = {}
    params = {**config, **params}
    base["parametros"] = params
    return base


def _novo(
    codigo: str,
    regras: dict[str, Any],
    config: dict[str, Any],
    evidencias: dict[str, Any],
    chave: str = "",
    **formato: Any,
) -> Diagnostico | None:
    regra = _obter_regra(codigo, regras, config)
    if regra is None:
        return None
    descricao = regra["descricao"].format(**formato) if formato else regra["descricao"]
    return Diagnostico(
        codigo=codigo,
        categoria=regra["categoria"],
        severidade=regra["severidade"],
        titulo=regra["titulo"],
        descricao=descricao,
        evidencias=evidencias,
        causa_provavel=regra["causa"],
        recomendacao=regra["recomendacao"],
        chave_dedup=chave,
    )


def _pct_memoria(payload: PayloadIngest) -> float | None:
    mem = payload.memoria
    if not mem:
        return None
    if mem.percentual_utilizada is not None:
        return float(mem.percentual_utilizada)
    if mem.total_bytes and mem.utilizada_bytes is not None:
        return round(mem.utilizada_bytes * 100 / mem.total_bytes, 2)
    return None


def analisar(
    payload: PayloadIngest,
    anterior: Any | None,
    historico: list[Any],
    regras: dict[str, Any],
    config: dict[str, Any],
    ocorrencias_eventos: dict[str, int] | None = None,
) -> list[Diagnostico]:
    """Analisa uma coleta e devolve os diagnósticos aplicáveis."""
    if isinstance(payload, dict):
        payload = PayloadIngest.model_validate(payload)
    resultado: list[Diagnostico] = []
    ocorrencias_eventos = ocorrencias_eventos or {}

    # ---------------- Armazenamento ----------------
    volumes_anteriores: dict[str, float] = {}
    if anterior is not None and getattr(anterior, "volumes", None):
        for vol in anterior.volumes:
            if isinstance(vol, dict) and vol.get("unidade"):
                pct = vol.get("percentual_livre")
                if pct is None and vol.get("capacidade_bytes"):
                    pct = 100 * (vol.get("espaco_livre_bytes") or 0) / vol["capacidade_bytes"]
                if pct is not None:
                    volumes_anteriores[str(vol["unidade"])] = float(pct)

    for vol in payload.volumes:
        pct = vol.percentual_livre
        if pct is None and vol.capacidade_bytes:
            pct = 100 * (vol.espaco_livre_bytes or 0) / vol.capacidade_bytes
        pct = float(pct or 0)
        unidade = vol.unidade
        evidencias = {
            "unidade": unidade,
            "percentual_livre": pct,
            "espaco_livre_bytes": vol.espaco_livre_bytes,
            "capacidade_bytes": vol.capacidade_bytes,
        }
        if vol.falha_leitura:
            d = _novo("DISCO_FALHA_LEITURA", regras, config, evidencias, unidade, unidade=unidade)
            if d:
                resultado.append(d)
        if pct < float(config.get("disco_critico_percent", 5)):
            d = _novo("DISCO_CRITICO", regras, config, evidencias, unidade, unidade=unidade, pct=pct)
            if d:
                resultado.append(d)
        elif pct < float(config.get("disco_baixo_percent", 10)):
            d = _novo("DISCO_BAIXO", regras, config, evidencias, unidade, unidade=unidade, pct=pct)
            if d:
                resultado.append(d)
        elif pct < float(config.get("disco_atencao_percent", 20)):
            d = _novo("DISCO_ATENCAO", regras, config, evidencias, unidade, unidade=unidade, pct=pct)
            if d:
                resultado.append(d)
        anterior_pct = volumes_anteriores.get(unidade)
        reducao = float(config.get("disco_reducao_anormal_pp", 10))
        if anterior_pct is not None and anterior_pct - pct > reducao:
            d = _novo(
                "DISCO_REDUCAO_ANORMAL",
                regras,
                config,
                {**evidencias, "percentual_anterior": anterior_pct},
                unidade,
                unidade=unidade,
                delta=anterior_pct - pct,
            )
            if d:
                resultado.append(d)

    # ---------------- Memória ----------------
    pct_mem = _pct_memoria(payload)
    if pct_mem is not None:
        evid = {
            "percentual_utilizada": pct_mem,
            "total_bytes": payload.memoria.total_bytes if payload.memoria else None,
            "utilizada_bytes": payload.memoria.utilizada_bytes if payload.memoria else None,
        }
        if pct_mem > float(config.get("limite_ram_critico", 95)):
            d = _novo("MEMORIA_CRITICA", regras, config, evid, "", pct=pct_mem)
            if d:
                resultado.append(d)
        elif pct_mem > float(config.get("limite_ram_atencao", 90)):
            d = _novo("MEMORIA_ALTA", regras, config, evid, "", pct=pct_mem)
            if d:
                resultado.append(d)
        ultimas = [float(c.memoria_percent or 0) for c in historico[-3:] if c.memoria_percent is not None]
        if len(ultimas) >= 3 and all(v > 85 for v in ultimas):
            d = _novo("MEMORIA_TENDENCIA", regras, config, {"ultimas": ultimas}, "", n=len(ultimas))
            if d:
                resultado.append(d)

    # ---------------- CPU (exige consecutiveidade) ----------------
    cpu = float(payload.cpu.utilizacao_percent) if payload.cpu and payload.cpu.utilizacao_percent is not None else None
    if cpu is not None:
        anteriores = [float(c.cpu_percent or 0) for c in historico[-3:]]
        sequencia = anteriores + [cpu]
        necessarias = int(config.get("cpu_coletas_consecutivas", 3))
        if len(sequencia) >= necessarias and all(
            v > float(config.get("limite_cpu_critico", 95)) for v in sequencia[-necessarias:]
        ):
            d = _novo("CPU_CRITICO", regras, config, {"ultimas": sequencia[-necessarias:]}, "", pct=cpu, n=necessarias)
            if d:
                resultado.append(d)
        elif len(sequencia) >= necessarias and all(
            v > float(config.get("limite_cpu_atencao", 90)) for v in sequencia[-necessarias:]
        ):
            d = _novo("CPU_ALTO", regras, config, {"ultimas": sequencia[-necessarias:]}, "", pct=cpu, n=necessarias)
            if d:
                resultado.append(d)

    # ---------------- Eventos Windows ----------------
    erros = [e for e in payload.eventos if e.nivel in ("error", "critical")]
    if erros:
        d = _novo(
            "EVENTO_CRITICO",
            regras,
            config,
            {"quantidade": len(erros), "amostra": [e.model_dump(mode="json") for e in erros[:5]]},
            "",
            n=len(erros),
        )
        if d:
            resultado.append(d)

    agrupados: dict[str, list[Any]] = {}
    for ev in payload.eventos:
        chave = f"{ev.log}:{ev.origem}:{ev.event_id}:{ev.event_record_id or ''}"
        agrupados.setdefault(chave, []).append(ev)
    minimo_recorrencia = int(config.get("evento_recorrencia_min", 3))
    for chave, eventos in agrupados.items():
        total = len(eventos) + ocorrencias_eventos.get(chave, 0)
        if total >= minimo_recorrencia:
            ev = eventos[0]
            evid = {"evento": ev.model_dump(mode="json"), "ocorrencias": total}
            d = _novo(
                "EVENTO_RECORRENTE", regras, config, evid, chave,
                log=ev.log, event_id=ev.event_id, n=total,
            )
            if d:
                resultado.append(d)
        if any(e.event_id == 6008 for e in eventos):
            d = _novo(
                "REINICIO_INESPERADO", regras, config,
                {"evento": eventos[0].model_dump(mode="json")}, chave,
            )
            if d:
                resultado.append(d)

    # ---------------- Serviços ----------------
    for servico in payload.servicos:
        if servico.critico and servico.estado.strip().lower() not in ("running", "started", "em execução"):
            evid = {
                "nome": servico.nome,
                "nome_amigavel": servico.nome_amigavel,
                "estado": servico.estado,
                "tipo_inicializacao": servico.tipo_inicializacao,
            }
            d = _novo(
                "SERVICO_CRITICO_PARADO", regras, config, evid, servico.nome,
                nome=servico.nome, nome_amigavel=servico.nome_amigavel or servico.nome,
            )
            if d:
                resultado.append(d)

    # ---------------- Rede ----------------
    rede = payload.rede
    if rede is not None:
        ip_valido = False
        if rede.ip:
            try:
                ipaddress.ip_address(rede.ip.strip())
                ip_valido = True
            except ValueError:
                ip_valido = False
        if not ip_valido:
            d = _novo("REDE_IP_AUSENTE", regras, config, {"ip": rede.ip}, "", )
            if d:
                resultado.append(d)
        if not rede.gateway or not rede.gateway.strip():
            d = _novo("REDE_SEM_GATEWAY", regras, config, {"gateway": rede.gateway}, "")
            if d:
                resultado.append(d)
        if anterior is not None and getattr(anterior, "rede", None):
            ip_anterior = (anterior.rede or {}).get("ip") if isinstance(anterior.rede, dict) else None
            if ip_anterior and rede.ip and ip_anterior != rede.ip:
                d = _novo(
                    "REDE_MUDANCA_IP", regras, config,
                    {"ip_anterior": ip_anterior, "ip_atual": rede.ip}, "",
                    anterior=ip_anterior, atual=rede.ip,
                )
                if d:
                    resultado.append(d)

    # ---------------- Defender ----------------
    defender = payload.defender
    if defender is not None:
        if defender.antivirus_enabled is False:
            d = _novo("DEFENDER_DESATIVADO", regras, config, {"antivirus_enabled": False}, "")
            if d:
                resultado.append(d)
        if defender.real_time_enabled is False:
            d = _novo("DEFENDER_TEMPO_REAL_DESATIVADO", regras, config, {"real_time_enabled": False}, "")
            if d:
                resultado.append(d)
        desatualizado = defender.assinaturas_atualizadas is False
        if defender.ultima_atualizacao_assinaturas is not None:
            limite = datetime.now(timezone.utc) - timedelta(days=int(config.get("defender_dias_assinaturas", 7)))
            if defender.ultima_atualizacao_assinaturas < limite:
                desatualizado = True
        if desatualizado:
            d = _novo(
                "DEFENDER_ASSINATURAS_DESATUALIZADAS", regras, config,
                {"assinaturas_atualizadas": defender.assinaturas_atualizadas,
                 "ultima_atualizacao": defender.ultima_atualizacao_assinaturas.isoformat() if defender.ultima_atualizacao_assinaturas else None},
                "",
            )
            if d:
                resultado.append(d)

    # ---------------- Temporários ----------------
    total_temp = sum((t.bytes or 0) for t in payload.temporarios)
    limite_temp = int(config.get("temporarios_limite_bytes", 2 * 1024**3))
    if total_temp > limite_temp:
        d = _novo(
            "TEMPORARIOS_GRANDES", regras, config,
            {"total_bytes": total_temp, "diretorios": [t.model_dump(mode="json") for t in payload.temporarios]},
            "", gib=total_temp / 1024**3,
        )
        if d:
            resultado.append(d)

    return resultado
