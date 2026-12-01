"""
Schemas Pydantic (DTOs) para a API Web.
"""

from typing import List, Optional
from datetime import datetime
from pydantic import BaseModel, Field, ConfigDict
from src.core.enums import JobStatus, ItemStatus, TaskType


# Autenticação web
class RegisterRequest(BaseModel):
    token: str = Field(..., description="Token de convite gerado pelo administrador")
    username: str = Field(..., min_length=3, max_length=100, description="Usuário web")
    password: str = Field(..., min_length=6, description="Senha web")
    name: Optional[str] = Field(None, description="Nome amigável")


class LoginRequest(BaseModel):
    username: str
    password: str


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    name: Optional[str]
    is_admin: bool
    is_active: bool
    created_at: datetime


class InviteCreate(BaseModel):
    expires_in_hours: Optional[int] = Field(None, ge=1, le=720)
    max_uses: int = Field(1, ge=1, le=10)


class InviteResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    token: Optional[str] = None
    expires_at: datetime
    used_at: Optional[datetime] = None
    max_uses: int
    uses_count: int
    revoked: bool
    created_at: datetime


# Credenciais
class CredentialCreate(BaseModel):
    gov_username: str = Field(..., description="Usuário de acesso ao Governo Digital")
    password: str = Field(..., description="Senha de acesso ao Governo Digital")


class CredentialResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    gov_username: str
    created_at: datetime
    updated_at: datetime


# Criação de Jobs
class JobCreate(BaseModel):
    """
    A conta do Governo Digital é derivada da credencial do usuário autenticado;
    o cliente não informa `gov_username`.
    """
    task_type: TaskType = Field(TaskType.INCORPORAR, description="Tipo de tarefa (incorporar ou receber)")

    # Parâmetros para tarefa de incorporação
    origem: Optional[str] = Field(None, description="Órgão de Origem")
    ntermo: Optional[str] = Field(None, description="Número do Termo de Transferência")
    descricao: Optional[str] = Field(None, description="Descrição do Bem")
    destino: Optional[str] = Field(None, description="Unidade de Destino")
    rps_input: Optional[str] = Field(None, description="Texto com RPs (ex: 100:105, 106, 107\\n108)")

    dry_run: bool = Field(False, description="Executa em modo simulação sem efetivar alterações destrutivas")


class BatchItem(BaseModel):
    """Item individual com sua própria descrição (planilha heterogênea)."""
    rp: str = Field(..., description="Número do RP/Patrimônio")
    description: str = Field("", description="Descrição do bem deste item")
    origem: Optional[str] = Field(None, description="Órgão de origem específico da linha (opcional)")
    ntermo: Optional[str] = Field(None, description="Nº do termo específico da linha (opcional)")
    destino: Optional[str] = Field(None, description="Unidade de destino específica da linha (opcional)")


class JobBatchCreate(BaseModel):
    """Criação de um job a partir de múltiplos itens com descrições diferentes."""
    task_type: TaskType = Field(TaskType.INCORPORAR, description="Tipo de tarefa")
    items: List[BatchItem] = Field(..., description="Lista de itens com RP e descrição individual")

    # Valores padrão/herdados caso a linha não informe
    origem: Optional[str] = Field(None, description="Órgão de Origem padrão")
    ntermo: Optional[str] = Field(None, description="Nº do Termo padrão")
    destino: Optional[str] = Field(None, description="Unidade de Destino padrão")

    dry_run: bool = Field(False, description="Executa em modo simulação sem efetivar alterações destrutivas")


class SpreadsheetPreviewItem(BaseModel):
    rp: str
    description: str
    origem: Optional[str] = None
    ntermo: Optional[str] = None
    destino: Optional[str] = None


class SpreadsheetParseResponse(BaseModel):
    """Resposta do endpoint de preview da planilha."""
    items: List[SpreadsheetPreviewItem]
    invalid_rows: List[str]
    detected_columns: dict
    total_items: int
    group_count: int


class JobReprocessRequest(BaseModel):
    dry_run: bool = Field(False, description="Reprocessar em modo simulação")


# Itens do Job
class JobItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    item_identifier: str
    status: ItemStatus
    description_expected: Optional[str] = None
    error_message: Optional[str] = None
    created_at: datetime
    finished_at: Optional[datetime] = None


# Evidências internas de diagnóstico
class JobEvidenceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    item_identifier: Optional[str]
    evidence_type: str
    file_path: str
    created_at: datetime


# Resumo do Job
class JobResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    gov_username: str
    task_type: TaskType
    status: JobStatus
    dry_run: bool
    total_items: int
    processed_items: int
    success_items: int
    failed_items: int
    current_step: Optional[str]
    error_summary: Optional[str]
    created_at: datetime
    started_at: Optional[datetime]
    finished_at: Optional[datetime]


class JobDetailResponse(JobResponse):
    model_config = ConfigDict(from_attributes=True)

    items: List[JobItemResponse] = []
    evidences: List[JobEvidenceResponse] = []


# Catálogos
class OrgaoResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nome: str


class UnidadeResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nome: str
