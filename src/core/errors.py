"""
Módulo de erros de domínio e tradutor de erros técnicos para mensagens amigáveis na UI.
"""

from typing import Union


class AutomationBaseError(Exception):
    """Exceção base para falhas na automação."""
    def __init__(self, message: str, friendly_message: str = None):
        super().__init__(message)
        self.friendly_message = friendly_message or message


class LoginFailedError(AutomationBaseError):
    """Falha de autenticação no Governo Digital ou SispatWeb."""
    def __init__(self, message: str = "Falha no login"):
        super().__init__(message, friendly_message="Usuário ou senha incorretos ou GovDigital inacessível.")


class SessionLockedError(AutomationBaseError):
    """Sessão concorrente bloqueada para o usuário do Governo Digital."""
    def __init__(self, message: str = "Sessão já em uso"):
        super().__init__(
            message,
            friendly_message="Usuário já possui uma tarefa em execução. Aguardando liberação da sessão do Governo Digital."
        )


class ItemNotFoundError(AutomationBaseError):
    """RP ou termo não localizado no portal."""
    def __init__(self, item_id: str):
        super().__init__(
            f"Item {item_id} não encontrado na lista.",
            friendly_message=f"RP {item_id} não encontrado no filtro ou já foi incorporado anteriormente."
        )


class DescriptionMismatchError(AutomationBaseError):
    """Descrição do item no sistema diverge do valor esperado."""
    def __init__(self, expected: str, actual: str):
        super().__init__(
            f"Descrição divergente: esperado '{expected}', encontrado '{actual}'",
            friendly_message=f"Descrição divergente do sistema (esperado: '{expected}', encontrado: '{actual}')."
        )


class DestinoNotFoundError(AutomationBaseError):
    """Unidade de destino não localizada na busca modal."""
    def __init__(self, destino: str):
        super().__init__(
            f"Unidade de destino '{destino}' não encontrada.",
            friendly_message=f"Unidade de destino '{destino}' não encontrada na pesquisa do SispatWeb."
        )


class TimeoutAutomationError(AutomationBaseError):
    """Tempo limite excedido aguardando resposta da página do SispatWeb."""
    def __init__(self, action_name: str = "operação"):
        super().__init__(
            f"Timeout ao executar {action_name}",
            friendly_message=f"Tempo limite excedido ao comunicar com o SispatWeb durante {action_name}."
        )


def map_automation_error_to_friendly_message(error: Union[Exception, str]) -> str:
    """
    Traduz exceções do Playwright ou erros técnicos para mensagens amigáveis e objetivas
    para exibição na interface do usuário (tabela de itens / resumo do job).
    """
    if isinstance(error, AutomationBaseError) and error.friendly_message:
        return error.friendly_message

    err_str = str(error)

    if "TimeoutError" in err_str or "Timeout" in err_str:
        if "form_login" in err_str or "login" in err_str.lower():
            return "Tempo limite excedido na página de login do Governo Digital."
        if "imprimir_depois_button" in err_str or "Incorporar" in err_str:
            return "Tempo limite excedido na confirmação de incorporação do bem."
        return "Tempo limite excedido ao aguardar resposta do SispatWeb."

    if "Credenciais" in err_str or "credentials" in err_str.lower():
        return "Credenciais do Governo Digital não configuradas ou inválidas."

    if "não corresponde à descrição esperada" in err_str or "descrição" in err_str.lower():
        return "Descrição informada diverge do bem localizado no SispatWeb."

    if "não encontrado" in err_str.lower():
        return "Item não localizado nos resultados filtrados."

    if "strict mode violation" in err_str:
        return "Múltiplos elementos encontrados na tela do SispatWeb."

    if "Connection refused" in err_str or "net::ERR_" in err_str:
        return "Falha de conexão com os servidores do SispatWeb/Governo Digital."

    # Mensagem enxuta padrão sem expor traces brutos
    clean_msg = err_str.strip().split("\n")[0]
    return f"Falha na operação: {clean_msg}" if len(clean_msg) < 80 else "Falha ao processar o item no SispatWeb."
