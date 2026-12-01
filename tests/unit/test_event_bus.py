"""
Testes unitários para o filtro de usuário no barramento de eventos SSE.
"""

import asyncio

from src.orchestration.events import JobEventBus


def test_events_are_delivered_only_to_own_user():
    bus = JobEventBus()
    user_1_queue = bus.subscribe(user_id=1)
    user_2_queue = bus.subscribe(user_id=2)

    bus.publish_sync({"event": "job_finished", "user_id": 1, "job_id": 10})

    assert user_1_queue.get_nowait()["job_id"] == 10
    assert user_2_queue.empty()

    bus.unsubscribe(user_1_queue)
    bus.unsubscribe(user_2_queue)


def test_async_publish_respects_user_scope():
    async def run_test():
        bus = JobEventBus()
        q1 = bus.subscribe(user_id=1)
        q2 = bus.subscribe(user_id=2)

        await bus.publish({"event": "item_updated", "user_id": 2, "job_id": 20})

        assert q2.get_nowait()["job_id"] == 20
        assert q1.empty()

    asyncio.run(run_test())
