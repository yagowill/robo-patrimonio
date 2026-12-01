"""
Testes de integração para a API Web e a fila de processamento usando MockAutomationClient.
"""

import time
from src.core.enums import JobStatus


def test_health_check(client):
    res = client.get("/health")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "healthy"
    assert data["queue_started"] is True


def test_full_api_workflow_with_mock(auth_client):
    # 1. Cadastra a credencial do próprio usuário web
    cred_res = auth_client.post("/api/credentials", json={
        "gov_username": "usuario.teste",
        "password": "senha_segura_123"
    })
    assert cred_res.status_code == 201
    assert cred_res.json()["gov_username"] == "usuario.teste"

    # 2. Consulta catálogos
    orgaos_res = auth_client.get("/api/catalog/orgaos")
    assert orgaos_res.status_code == 200
    assert len(orgaos_res.json()) > 0

    unidades_res = auth_client.get("/api/catalog/unidades")
    assert unidades_res.status_code == 200
    assert len(unidades_res.json()) > 0

    # 3. Dispara job de incorporação com 4 RPs (100 a 102 terão sucesso, 999 simulará falha)
    job_payload = {
        "task_type": "incorporar",
        "origem": "SECRETARIA DE ESTADO DE EDUCACAO",
        "ntermo": "001/2026",
        "descricao": "Mesa de escritório",
        "destino": "UNIDADE DE PATRIMONIO",
        "rps_input": "100:102, 999",
        "dry_run": False
    }

    create_res = auth_client.post("/api/jobs", json=job_payload)
    assert create_res.status_code == 201
    job_data = create_res.json()
    job_id = job_data["id"]
    assert job_data["status"] == JobStatus.QUEUED.value
    assert job_data["total_items"] == 4

    # Aguarda o worker em segundo plano concluir a execução
    for _ in range(50):
        get_res = auth_client.get(f"/api/jobs/{job_id}")
        assert get_res.status_code == 200
        current_job = get_res.json()
        if current_job["status"] in (JobStatus.COMPLETED.value, JobStatus.COMPLETED_WITH_ERRORS.value, JobStatus.FAILED.value):
            break
        time.sleep(0.1)

    # 4. Valida os estados consolidados do Job
    assert current_job["status"] == JobStatus.COMPLETED_WITH_ERRORS.value
    assert current_job["total_items"] == 4
    assert current_job["success_items"] == 3
    assert current_job["failed_items"] == 1

    # 5. Valida os itens via /items com filtro de falhas
    items_failed_res = auth_client.get(f"/api/jobs/{job_id}/items?status=failed")
    assert items_failed_res.status_code == 200
    failed_items = items_failed_res.json()
    assert len(failed_items) == 1
    assert failed_items[0]["item_identifier"] == "999"
    assert "não encontrado no filtro" in failed_items[0]["error_message"]

    # 6. Testa reprocessamento dos itens com falha
    reprocess_res = auth_client.post(f"/api/jobs/{job_id}/reprocess", json={"dry_run": True})
    assert reprocess_res.status_code == 201
    new_job = reprocess_res.json()
    assert new_job["id"] != job_id
    assert new_job["total_items"] == 1
    assert new_job["dry_run"] is True


def test_reject_job_without_credentials(auth_client):
    res = auth_client.post("/api/jobs", json={
        "task_type": "incorporar",
        "origem": "SECRETARIA",
        "ntermo": "123",
        "descricao": "Item",
        "destino": "DESTINO",
        "rps_input": "100"
    })
    assert res.status_code == 400
    assert "Cadastre sua credencial" in res.json()["detail"]


def test_receive_workflow_with_mock(auth_client):
    # Cadastra credencial do usuário autenticado
    cred_res = auth_client.post("/api/credentials", json={
        "gov_username": "recebedor.teste",
        "password": "senha"
    })
    assert cred_res.status_code == 201

    # Dispara job de recebimento
    res = auth_client.post("/api/jobs", json={
        "task_type": "receber"
    })
    assert res.status_code == 201
    job_id = res.json()["id"]

    # Aguarda conclusão
    for _ in range(50):
        get_res = auth_client.get(f"/api/jobs/{job_id}")
        current_job = get_res.json()
        if current_job["status"] in (JobStatus.COMPLETED.value, JobStatus.COMPLETED_WITH_ERRORS.value):
            break
        time.sleep(0.1)

    assert current_job["status"] == JobStatus.COMPLETED.value
    assert current_job["success_items"] == 2
