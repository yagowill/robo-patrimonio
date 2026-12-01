"""
Rota de Server-Sent Events (SSE) para emissão de atualizações de status em tempo real.

Os eventos são filtrados pelo usuário autenticado, garantindo que cada cliente
receba apenas atualizações de jobs pertencentes a ele.
"""

import json
import asyncio
from fastapi import APIRouter, Depends, Request
from starlette.responses import StreamingResponse

from src.api.auth import get_current_user
from src.db.models import AppUser
from src.orchestration.events import event_bus

router = APIRouter(prefix="/api/events", tags=["Events"])


@router.get("")
async def sse_events(
    request: Request,
    current_user: AppUser = Depends(get_current_user),
):
    """
    Canal de Server-Sent Events (SSE) transmitindo mudanças de estado de jobs e itens
    para o usuário autenticado, filtrando por `user_id`.
    """
    queue = event_bus.subscribe(user_id=current_user.id)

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
                    continue

        finally:
            event_bus.unsubscribe(queue)

    return StreamingResponse(event_generator(), media_type="text/event-stream")
