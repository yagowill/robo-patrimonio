"""
Testes unitários para mapeamento de erros técnicos para mensagens amigáveis na UI.
"""

from src.core.errors import (
    map_automation_error_to_friendly_message,
    ItemNotFoundError,
    DescriptionMismatchError,
    LoginFailedError,
    SessionLockedError,
    TimeoutAutomationError
)


def test_map_domain_exceptions():
    err_not_found = ItemNotFoundError("999888")
    assert "RP 999888 não encontrado no filtro" in map_automation_error_to_friendly_message(err_not_found)

    err_mismatch = DescriptionMismatchError("Cadeira", "Mesa")
    assert "Descrição divergente" in map_automation_error_to_friendly_message(err_mismatch)

    err_login = LoginFailedError()
    assert "Usuário ou senha incorretos" in map_automation_error_to_friendly_message(err_login)

    err_lock = SessionLockedError()
    assert "já possui uma tarefa em execução" in map_automation_error_to_friendly_message(err_lock)

    err_timeout = TimeoutAutomationError("confirmação")
    assert "Tempo limite excedido" in map_automation_error_to_friendly_message(err_timeout)


def test_map_playwright_string_errors():
    timeout_login = "playwright._impl._errors.TimeoutError: Timeout 30000ms exceeded while waiting for selector 'input[id=\"form_login:login_username\"]'"
    assert "login do Governo Digital" in map_automation_error_to_friendly_message(timeout_login)

    mismatch_str = "A descrição do primeiro item 'MESA' não corresponde à descrição esperada 'CADEIRA'"
    assert "Descrição informada diverge" in map_automation_error_to_friendly_message(mismatch_str)

    generic_err = "Item não encontrado na tabela de patrimônios"
    assert "Item não localizado" in map_automation_error_to_friendly_message(generic_err)
