"""
Testes de integração para jobs em lote com múltiplas descrições por planilha.
"""

import time
from src.core.enums import JobStatus, ItemStatus
from src.orchestration.queue import job_queue
from src.automation.mock_client import MockAutomationClient


class RecordingMockClient(MockAutomationClient):
    """Mock que registra as filtragens aplicadas pelo runner."""
    filter_calls_by_class = []

    def filter_incorporar(self, origem, ntermo, descricao):
        self.filter_calls_by_class.append((origem, ntermo, descricao))
        super().filter_incorporar(origem, ntermo, descricao)


def test_batch_job_groups_filters_by_description(auth_client):
    # Credencial
    auth_client.post("/api/credentials", json={
        "gov_username": "lote.test",
        "password": "senha"
    })

    RecordingMockClient.filter_calls_by_class.clear()
    job_queue.set_client_class(RecordingMockClient)

    payload = {
        "task_type": "incorporar",
        "origem": "FISP - FUNDO DE INVESTIMENTO EM SEGURANÇA PÚBLICA",
        "ntermo": "001/2026",
        "destino": "UNIDADE DE PATRIMONIO",
        "items": [
            {"rp": "1001", "description": "CADEIRA GIRATORIA"},
            {"rp": "1002", "description": "CADEIRA GIRATORIA"},
            {"rp": "2001", "description": "MICROCOMPUTADOR CORE I5"},
            {"rp": "3001", "description": "MESA DE ESCRITORIO"},
        ],
        "dry_run": False
    }

    res = auth_client.post("/api/jobs/batch", json=payload)
    assert res.status_code == 201
    job_id = res.json()["id"]
    assert res.json()["total_items"] == 4

    for _ in range(50):
        current_job = auth_client.get(f"/api/jobs/{job_id}").json()
        if current_job["status"] in (JobStatus.COMPLETED.value, JobStatus.COMPLETED_WITH_ERRORS.value):
            break
        time.sleep(0.1)

    assert current_job["status"] == JobStatus.COMPLETED.value
    assert current_job["success_items"] == 4
    assert current_job["failed_items"] == 0

    # O filtro deve ser aplicado uma única vez por descrição distinta (3 grupos)
    assert len(RecordingMockClient.filter_calls_by_class) == 3
    descriptions = [call[2] for call in RecordingMockClient.filter_calls_by_class]
    assert descriptions == [
        "CADEIRA GIRATORIA",
        "MICROCOMPUTADOR CORE I5",
        "MESA DE ESCRITORIO",
    ]

    # Cada item deve manter sua descrição individual
    items = auth_client.get(f"/api/jobs/{job_id}/items").json()
    descriptions_by_rp = {item["item_identifier"]: item["description_expected"] for item in items}
    assert descriptions_by_rp["1001"] == "CADEIRA GIRATORIA"
    assert descriptions_by_rp["2001"] == "MICROCOMPUTADOR CORE I5"
    assert all(item["status"] == ItemStatus.INCORPORATED.value for item in items)

    job_queue.set_client_class(MockAutomationClient)


def test_spreadsheet_preview_endpoint(auth_client):
    content = (
        b"RP;Descricao\n"
        b"10;AR CONDICIONADO\n"
        b"11;AR CONDICIONADO\n"
        b"12;NOTEBOOK\n"
    )

    res = auth_client.post(
        "/api/jobs/parse-spreadsheet",
        files={"file": ("entrada.csv", content, "text/csv")}
    )

    assert res.status_code == 200
    data = res.json()
    assert data["total_items"] == 3
    assert data["group_count"] == 2
    assert len(data["items"]) == 3


def test_ui_has_default_catalog_values(client):
    res = client.get("/")
    assert res.status_code == 200
    html = res.text

    # Valores padrão mais usados devem estar presentes no frontend
    assert "buildOptions(orgaos, 'FISP')" in html
    assert "buildOptions(unidades, 'UNIDADE DE PATRIMONIO')" in html
    assert "Importar Planilha" in html
    # A área administrativa deve estar dentro do dashboard (e não dentro do painel de login)
    dashboard_pos = html.index('<main id="dashboard"')
    admin_area_pos = html.index('id="admin-invite-area"')
    assert admin_area_pos > dashboard_pos
