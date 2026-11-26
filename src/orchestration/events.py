"""
Barramento de eventos em memória (Pub/Sub) para transmissão de atualizações de estado
de jobs e itens em tempo real (SSE / WebSocket).
"""

import asyncio
from typing import Dict, Set, Any


class JobEventBus:
    """
    Distribuidor de eventos assíncronos para clientes conectados via Server-Sent Events.
    """

    def __init__(self):
        self._subscribers: Set[asyncio.Queue] = set()

    def subscribe(self) -> asyncio.Queue:
        """Registra um novo cliente consumidor."""
        queue: asyncio.Queue = asyncio.Queue()
        self._subscribers.add(queue)
        return queue

    def unsubscribe(self, queue: asyncio.Queue):
        """Remove o cliente consumidor desconectado."""
        self._subscribers.discard(queue)

    def publish_sync(self, event_data: Dict[str, Any]):
        """
        Publica um evento a partir de uma thread síncrona (worker) para todos
        os assinantes assíncronos no event loop.
        """
        for queue in list(self._subscribers):
            try:
                queue.put_nowait(event_data)
            except Exception:
                pass

    async def publish(self, event_data: Dict[str, Any]):
        """Publica um evento assíncrono."""
        for queue in list(self._subscribers):
            await queue.put(event_data)


# Instância global do barramento de eventos
event_bus = JobEventBus()
