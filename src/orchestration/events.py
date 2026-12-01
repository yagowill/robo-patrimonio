"""
Barramento de eventos em memória (Pub/Sub) para transmissão de atualizações de estado
de jobs e itens em tempo real (SSE / WebSocket).

Cada assinante pode estar vinculado a um usuário web: eventos de outros usuários
não são entregues, garantindo isolamento entre sessões.
"""

import asyncio
from typing import Any, Dict, Optional, Set, Tuple


class JobEventBus:
    """Distribuidor de eventos assíncronos para clientes conectados via SSE."""

    def __init__(self):
        self._subscribers: Set[Tuple[asyncio.Queue, Optional[int]]] = set()

    def subscribe(self, user_id: Optional[int] = None) -> asyncio.Queue:
        """Registra um novo cliente consumidor, opcionalmente escopo por usuário."""
        queue: asyncio.Queue = asyncio.Queue()
        self._subscribers.add((queue, user_id))
        return queue

    def unsubscribe(self, queue: asyncio.Queue):
        """Remove o cliente consumidor desconectado."""
        for subscriber in list(self._subscribers):
            if subscriber[0] is queue:
                self._subscribers.discard(subscriber)

    @staticmethod
    def _should_deliver(event_data: Dict[str, Any], subscriber_user_id: Optional[int]) -> bool:
        """Verifica se o evento pode ser entregue ao assinante."""
        event_user_id = event_data.get("user_id")
        if subscriber_user_id is None:
            return True
        return event_user_id == subscriber_user_id

    def publish_sync(self, event_data: Dict[str, Any]):
        """Publica um evento a partir de uma thread síncrona (worker)."""
        for queue, user_id in list(self._subscribers):
            if not self._should_deliver(event_data, user_id):
                continue
            try:
                queue.put_nowait(event_data)
            except Exception:
                pass

    async def publish(self, event_data: Dict[str, Any]):
        """Publica um evento assíncrono."""
        for queue, user_id in list(self._subscribers):
            if self._should_deliver(event_data, user_id):
                await queue.put(event_data)


# Instância global do barramento de eventos
event_bus = JobEventBus()
