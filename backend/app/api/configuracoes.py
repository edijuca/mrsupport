"""Configurações operacionais e regras de diagnóstico configuráveis."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.api.deps import admin_ou_tecnico, somente_admin, usuario_atual
from app.core.database import get_db
from app.models.models import RegraDiagnostico
from app.schemas.api import ConfigUpdate, RegraUpdate
from app.services.auditoria import registrar
from app.services.configuracoes import PADROES, SOMENTE_LEITURA, carregar, atualizar

router = APIRouter(prefix="/configuracoes", tags=["configurações"])


@router.get("")
def listar(
    db: Session = Depends(get_db), _: object = Depends(admin_ou_tecnico)
) -> dict:
    valores = carregar(db)
    return {
        "valores": valores,
        "somente_leitura": sorted(SOMENTE_LEITURA),
        "descricoes": {chave: chave.replace("_", " ") for chave in PADROES},
    }


@router.patch("")
def alterar(
    dados: ConfigUpdate,
    request: Request,
    db: Session = Depends(get_db),
    atual: object = Depends(somente_admin),
) -> dict:
    alteradas = atualizar(db, dados.valores)
    registrar(
        db,
        acao="CONFIGURACAO_ALTERADA",
        usuario_id=getattr(atual, "id", None),
        alvo_tipo="configuracao",
        detalhes={"chaves": alteradas, "novos_valores": {
            k: v for k, v in dados.valores.items() if k in alteradas
        }},
        request=request,
    )
    db.commit()
    return {"alteradas": alteradas, "valores": carregar(db)}


@router.get("/regras")
def listar_regras(
    db: Session = Depends(get_db), _: object = Depends(admin_ou_tecnico)
) -> dict:
    regras = db.query(RegraDiagnostico).order_by(RegraDiagnostico.codigo.asc()).all()
    return {
        "itens": [
            {
                "codigo": r.codigo,
                "categoria": r.categoria,
                "severidade": r.severidade,
                "titulo": r.titulo,
                "descricao_template": r.descricao_template,
                "causa_provavel": r.causa_provavel,
                "recomendacao": r.recomendacao,
                "parametros": r.parametros,
                "ativa": r.ativa,
            }
            for r in regras
        ],
        "total": len(regras),
    }


@router.patch("/regras/{codigo}")
def alterar_regra(
    codigo: str,
    dados: RegraUpdate,
    request: Request,
    db: Session = Depends(get_db),
    atual: object = Depends(somente_admin),
) -> dict:
    regra = db.get(RegraDiagnostico, codigo)
    if regra is None:
        from fastapi import HTTPException

        raise HTTPException(status_code=404, detail="Regra não encontrada")
    alteracoes = dados.model_dump(exclude_none=True)
    for campo, valor in alteracoes.items():
        setattr(regra, campo, valor)
    registrar(
        db,
        acao="REGRA_DIAGNOSTICO_ALTERADA",
        usuario_id=getattr(atual, "id", None),
        alvo_tipo="regra_diagnostico",
        alvo_id=codigo,
        detalhes=alteracoes,
        request=request,
    )
    db.commit()
    return {
        "codigo": regra.codigo,
        "ativa": regra.ativa,
        "severidade": regra.severidade,
        "parametros": regra.parametros,
    }
