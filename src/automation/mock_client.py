"""
Cliente de automação simulado (Mock) para desenvolvimento e testes automatizados.
Permite validar toda a esteira de orquestração, regras de concorrência/lock,
API e transição de estados sem depender de conexão externa nem do SispatWeb real.
"""

from typing import Dict, Any, Optional, Callable
from src.core.errors import LoginFailedError, ItemNotFoundError, DescriptionMismatchError


class MockAutomationClient:
    """
    Mock do AutomationClient com comportamento determinístico e configurável para testes.
    """

    def __init__(
        self,
        headless: bool = True,
        timeout_ms: int = 5000,
        log_callback: Optional[Callable[[str], None]] = None,
        fail_login: bool = False,
        fail_items: Optional[list] = None,
        mismatch_items: Optional[list] = None,
        total_receive_terms: int = 2
    ):
        self.headless = headless
        self.timeout_ms = timeout_ms
        self.log_callback = log_callback or (lambda msg: None)

        self.fail_login = fail_login
        self.fail_items = set(fail_items or ["999", "ERRO"])
        self.mismatch_items = set(mismatch_items or ["MISMATCH"])
        self.total_receive_terms = total_receive_terms
        self.terms_received_count = 0

        self.is_browser_started = False
        self.is_logged_in = False
        self.captured_evidences = []
        self.filter_calls = []
        self.incorporate_calls = []

    def start_browser(self):
        self.is_browser_started = True

    def stop_browser(self):
        self.is_browser_started = False
        self.is_logged_in = False

    def login(self, username: str, password: str) -> bool:
        self.start_browser()
        if self.fail_login or password == "wrong_password" or not username:
            raise LoginFailedError("Credenciais inválidas no mock.")
        self.is_logged_in = True
        return True

    def navigate_to_incorporar(self):
        pass

    def filter_incorporar(self, origem: str, ntermo: str, descricao: str):
        self.filter_calls.append((origem, ntermo, descricao))

    def incorporate_item(
        self,
        rp: str,
        destino: str,
        descricao_esperada: str,
        dry_run: bool = False
    ) -> Dict[str, Any]:
        self.incorporate_calls.append((rp, descricao_esperada, destino))

        if rp in self.mismatch_items:
            raise DescriptionMismatchError(expected=descricao_esperada, actual="DIVERGENTE NO SISTEMA")

        if rp in self.fail_items:
            raise ItemNotFoundError(rp)

        return {
            "success": True,
            "rp": rp,
            "description": descricao_esperada or "Mesa de escritório",
            "dry_run": dry_run,
            "message": "Incorporado com sucesso (mock)."
        }

    def navigate_to_receber(self):
        pass

    def receive_next_transfer(self, dry_run: bool = False) -> Dict[str, Any]:
        if self.terms_received_count >= self.total_receive_terms:
            return {"has_more": False, "message": "Nenhum termo restante."}

        self.terms_received_count += 1
        return {
            "has_more": True,
            "success": True,
            "dry_run": dry_run,
            "message": f"Termo nº {self.terms_received_count} recebido com sucesso."
        }

    def capture_evidence(self, job_id: int, item_identifier: Optional[str] = None, prefix: str = "mock") -> tuple:
        mock_png = f"/tmp/mock_evidence_job_{job_id}_{item_identifier}.png"
        mock_html = f"/tmp/mock_evidence_job_{job_id}_{item_identifier}.html"
        self.captured_evidences.append((mock_png, mock_html))
        return mock_png, mock_html
