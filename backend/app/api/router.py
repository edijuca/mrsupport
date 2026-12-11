"""Agregador de rotas versionadas."""

from fastapi import APIRouter

from app.api import admin, agent, alertas, auth, clientes, computadores, configuracoes, dashboard, inventario

api = APIRouter(prefix="/api/v1")
api.include_router(auth.router)
api.include_router(agent.router)
api.include_router(dashboard.router)
api.include_router(computadores.router)
api.include_router(alertas.router)
api.include_router(clientes.router)
api.include_router(inventario.router)
api.include_router(configuracoes.router)
api.include_router(admin.router)
