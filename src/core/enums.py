"""
Definição dos Enums de estado para Jobs, Itens e Tipos de Tarefas.
"""

from enum import Enum


class JobStatus(str, Enum):
    """Status do Job geral de automação."""
    QUEUED = "queued"                          # Na fila (aguardando liberação de lock/sessão ou worker)
    PROCESSING = "processing"                  # Em processamento
    COMPLETED = "completed"                    # Concluído com sucesso total
    COMPLETED_WITH_ERRORS = "completed_with_errors"  # Concluído, porém com itens falhos
    FAILED = "failed"                          # Falha geral no job (ex: falha de login)


class ItemStatus(str, Enum):
    """Status individual de cada RP ou termo patrimonial."""
    PENDING = "pending"          # Pendente de processamento
    INCORPORATED = "incorporated"  # Incorporado com sucesso
    RECEIVED = "received"        # Termo recebido com sucesso
    FAILED = "failed"            # Falha no processamento deste item específico


class TaskType(str, Enum):
    """Tipo de tarefa executada no SispatWeb."""
    INCORPORAR = "incorporar"
    RECEBER = "receber"
