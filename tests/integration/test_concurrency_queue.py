"""
Testes de integração para validação do lock de sessão única por usuário do Governo Digital na fila.
"""

import time
from src.core.enums import JobStatus
from src.orchestration.lock import session_lock_manager


def test_sequential_execution_for_same_user_account(client):
    # Cadastra credencial
    client.post("/api/credentials", json={
        "gov_username": "maria.concorrente",
        "password": "senha"
    })

    # Simula lock ativo temporário na conta
    session_lock_manager.acquire("maria.concorrente", job_id=9999)

    # Dispara Job enquanto a conta está bloqueada externamente
    res = client.post("/api/jobs", json={
        "gov_username": "maria.concorrente",
        "task_type": "incorporar",
        "origem": "SECRETARIA DE ESTADO DE EDUCACAO",
        "ntermo": "01",
        "descricao": "Item",
        "destino": "UNIDADE DE PATRIMONIO",
        "rps_input": "1001:1002"
    })
    assert res.status_code == 201
    job_id = res.json()["id"]

    # Verifica que o Job fica no status QUEUED aguardando liberação
    time.sleep(0.2)
    job_res = client.get(f"/api/jobs/{job_id}").json()
    assert job_res["status"] == JobStatus.QUEUED.value
    assert "aguardando liberação" in job_res["current_step"].lower()

    # Agora libera a sessão do usuário
    session_lock_manager.release("maria.concorrente")

    # O worker deve adquirir a sessão e concluir o job
    for _ in range(50):
        current_job = client.get(f"/api/jobs/{job_id}").json()
        if current_job["status"] == JobStatus.COMPLETED.value:
            break
        time.sleep(0.1)

    assert current_job["status"] == JobStatus.COMPLETED.value
    assert current_job["success_items"] == 2
