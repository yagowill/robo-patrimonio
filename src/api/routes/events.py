"""
Rota de Server-Sent Events (SSE) para emissão de atualizações de status em tempo real.
"""

import json
import asyncio
from fastapi import APIRouter, Request
from starlette.responses import StreamingResponse
from src.orchestration.events import event_bus

router = APIRouter(prefix="/api/events", tags=["Events"])


@router.get("")
async def sse_events(request: Request):
    """
    Canal de Server-Sent Events (SSE) transmitindo mudanças de estado de jobs e itens.
    """
    queue = event_bus.subscribe()

    async def event_generator():
        try:
            # Envia ping de conexão
            yield f"data: {json.dumps({'event': 'connected', 'message': 'Conexão em tempo real estabelecida'})}\n\n"

            while True:
                # Verifica se o cliente desconectou
                if await request.is_disconnected():
                    break

                try:
                    event_data = await asyncio.wait_for(queue.get(), timeout=15.0)
                    yield f"data: {json.dumps(event_data)}\n\n"
                except asyncio.TimeoutError:
                    # Heartbeat keep-alive para evitar queda de conexão por proxy/navegador
                    yield ": keep-alive\n\n"
        finally:
            event_bus.unsubscribe(queue)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no"
        }
    )
