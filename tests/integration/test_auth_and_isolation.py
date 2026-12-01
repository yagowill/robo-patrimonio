"""
Testes de autenticação web, convites e isolamento entre usuários.
"""

import time

from src.core.enums import JobStatus


def test_protected_endpoints_require_login(client):
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/credentials").status_code == 401
    assert client.get("/api/jobs").status_code == 401
    assert client.get("/api/admin/invites").status_code == 401


def test_admin_invite_register_login_and_logout(client):
    admin_res = client.post("/api/auth/login", json={
        "username": "admin",
        "password": "admin123",
    })
    assert admin_res.status_code == 200

    invite_res = client.post("/api/admin/invites", json={"max_uses": 1})
    assert invite_res.status_code == 201
    token = invite_res.json()["token"]
    assert token

    # Convite não pode ser reutilizado
    register_payload = {
        "token": token,
        "username": "novousuario",
        "password": "senha456",
        "name": "Novo Usuário",
    }
    res = client.post("/api/auth/register", json=register_payload)
    assert res.status_code == 201
    assert res.json()["is_admin"] is False

    reused = client.post("/api/auth/register", json={**register_payload, "username": "outro"})
    assert reused.status_code == 400

    login_res = client.post("/api/auth/login", json={
        "username": "novousuario",
        "password": "senha456",
    })
    assert login_res.status_code == 200
    assert client.get("/api/auth/me").json()["username"] == "novousuario"

    logout_res = client.post("/api/auth/logout")
    assert logout_res.status_code == 200
    assert client.get("/api/auth/me").status_code == 401


def test_non_admin_cannot_create_invites(auth_client):
    res = auth_client.post("/api/admin/invites", json={})
    assert res.status_code == 403


def test_credentials_are_scoped_per_user(auth_client, second_user_client):
    res = auth_client.post("/api/credentials", json={
        "gov_username": "conta.um",
        "password": "senha1",
    })
    assert res.status_code == 201

    # O segundo usuário não vê a credencial do primeiro
    other_creds = second_user_client.get("/api/credentials").json()
    assert other_creds == []

    # O segundo usuário não pode excluir a credencial do primeiro
    credential_id = res.json()["id"]
    delete_res = second_user_client.delete(f"/api/credentials/{credential_id}")
    assert delete_res.status_code == 404

    # O mesmo gov_username não pode ser vinculado a outro usuário
    conflict = second_user_client.post("/api/credentials", json={
        "gov_username": "conta.um",
        "password": "outrasenha",
    })
    assert conflict.status_code == 409


def test_jobs_and_history_are_isolated_between_users(auth_client, second_user_client):
    auth_client.post("/api/credentials", json={
        "gov_username": "conta.um",
        "password": "senha1",
    })
    second_user_client.post("/api/credentials", json={
        "gov_username": "conta.dois",
        "password": "senha2",
    })

    res = auth_client.post("/api/jobs", json={
        "task_type": "receber",
        "dry_run": True,
    })
    assert res.status_code == 201
    job_id = res.json()["id"]

    # O segundo usuário não vê detalhes, itens, evidências nem histórico do primeiro
    assert second_user_client.get(f"/api/jobs/{job_id}").status_code == 404
    assert second_user_client.get(f"/api/jobs/{job_id}/items").status_code == 404
    assert second_user_client.get(f"/api/jobs/{job_id}/evidences").status_code == 404
    assert all(job["id"] != job_id for job in second_user_client.get("/api/jobs").json())

    # Reprocessamento também é protegido
    for _ in range(50):
        current = auth_client.get(f"/api/jobs/{job_id}").json()
        if current["status"] in (JobStatus.COMPLETED.value, JobStatus.COMPLETED_WITH_ERRORS.value):
            break
        time.sleep(0.1)

    reprocess = second_user_client.post(f"/api/jobs/{job_id}/reprocess", json={})
    assert reprocess.status_code == 404
