"""Rate limit em memória (processo único do uvicorn).

Chaves são sempre hashes ou IPs — nunca tokens em claro.
"""

from __future__ import annotations

import threading
import time
from collections import defaultdict, deque

_JANELAS: dict[str, deque[float]] = defaultdict(deque)
_TRAVA = threading.Lock()


class LimiteExcedido(Exception):
    def __init__(self, retry_after: int) -> None:
        self.retry_after = retry_after
        super().__init__("Limite de requisições excedido")


def permitir(chave: str, limite: int, janela_segundos: int = 60) -> None:
    agora = time.monotonic()
    with _TRAVA:
        fila = _JANELAS[chave]
        while fila and agora - fila[0] >= janela_segundos:
            fila.popleft()
        if len(fila) >= limite:
            raise LimiteExcedido(max(1, int(janela_segundos - (agora - fila[0]))))
        fila.append(agora)
        # Limit grows with distinct keys; remove idle buckets occasionally.
        if len(_JANELAS) > 5000:
            for k in [k for k, v in _JANELAS.items() if not v]:
                _JANELAS.pop(k, None)
