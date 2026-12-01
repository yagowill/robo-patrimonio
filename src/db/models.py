"""
Modelos ORM com SQLAlchemy para persistência de Usuários, Credenciais Criptografadas,
Jobs de Automação, Itens de Processamento, Evidências e Catálogos (Órgãos/Unidades).
"""

from datetime import datetime
from sqlalchemy import (
    Column, Integer, String, Boolean, DateTime, ForeignKey, Text, Enum as SQLEnum
)
from sqlalchemy.orm import declarative_base, relationship
from src.core.enums import JobStatus, ItemStatus, TaskType

Base = declarative_base()


class Orgao(Base):
    """Tabela de órgãos de origem cadastrados no sistema (legada/compatível)."""
    __tablename__ = "orgaos"

    id = Column(Integer, primary_key=True, autoincrement=True)
    nome = Column(String(255), unique=True, nullable=False)


class UnidadeLocalizacao(Base):
    """Tabela de unidades de localização/destino cadastradas (legada/compatível)."""
    __tablename__ = "unidades_localizacao"

    id = Column(Integer, primary_key=True, autoincrement=True)
    nome = Column(String(255), unique=True, nullable=False)


class AppUser(Base):
    """Usuário da aplicação web (identidade independente da conta do Governo Digital)."""
    __tablename__ = "app_users"

    id = Column(Integer, primary_key=True, autoincrement=True)
    username = Column(String(100), unique=True, nullable=False, index=True)
    name = Column(String(255), nullable=True)
    password_hash = Column(Text, nullable=True)  # Hash da senha web (Argon2)
    is_admin = Column(Boolean, default=False, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    credentials = relationship("UserCredential", back_populates="user", cascade="all, delete-orphan")
    jobs = relationship("AutomationJob", back_populates="user", cascade="all, delete-orphan")
    sessions = relationship("AuthSession", back_populates="user", cascade="all, delete-orphan")


class AuthSession(Base):
    """Sessão autenticada do usuário web (token armazenado apenas como hash)."""
    __tablename__ = "auth_sessions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("app_users.id"), nullable=False, index=True)
    token_hash = Column(String(64), unique=True, nullable=False, index=True)
    expires_at = Column(DateTime, nullable=False)
    revoked = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    user = relationship("AppUser", back_populates="sessions")


class InviteToken(Base):
    """Convite gerado pelo admin para auto-cadastro de novos usuários web."""
    __tablename__ = "invite_tokens"

    id = Column(Integer, primary_key=True, autoincrement=True)
    token_hash = Column(String(64), unique=True, nullable=False, index=True)
    created_by_admin_id = Column(Integer, ForeignKey("app_users.id"), nullable=True, index=True)
    expires_at = Column(DateTime, nullable=False)
    used_at = Column(DateTime, nullable=True)
    max_uses = Column(Integer, default=1, nullable=False)
    uses_count = Column(Integer, default=0, nullable=False)
    revoked = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)


class UserCredential(Base):
    """Credenciais do Governo Digital criptografadas em repouso por usuário."""
    __tablename__ = "user_credentials"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("app_users.id"), nullable=False, index=True)
    gov_username = Column(String(100), nullable=False, index=True)
    encrypted_password = Column(Text, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    user = relationship("AppUser", back_populates="credentials")


class AutomationJob(Base):
    """Job de execução da automação (incorporar ou receber)."""
    __tablename__ = "automation_jobs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("app_users.id"), nullable=True, index=True)
    gov_username = Column(String(100), nullable=False, index=True)
    task_type = Column(SQLEnum(TaskType), nullable=False)
    status = Column(SQLEnum(JobStatus), default=JobStatus.QUEUED, nullable=False, index=True)

    # Parâmetros da tarefa em JSON (ex: origem, termo, descrição, destino)
    params_json = Column(Text, nullable=True)
    dry_run = Column(Boolean, default=False, nullable=False)

    total_items = Column(Integer, default=0, nullable=False)
    processed_items = Column(Integer, default=0, nullable=False)
    success_items = Column(Integer, default=0, nullable=False)
    failed_items = Column(Integer, default=0, nullable=False)

    current_step = Column(String(255), nullable=True, default="Aguardando início")
    error_summary = Column(Text, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    started_at = Column(DateTime, nullable=True)
    finished_at = Column(DateTime, nullable=True)

    user = relationship("AppUser", back_populates="jobs")
    items = relationship("JobItem", back_populates="job", cascade="all, delete-orphan", order_by="JobItem.id")
    evidences = relationship("JobEvidence", back_populates="job", cascade="all, delete-orphan")


class JobItem(Base):
    """Item individual pertencente a um job (RP ou Termo)."""
    __tablename__ = "job_items"

    id = Column(Integer, primary_key=True, autoincrement=True)
    job_id = Column(Integer, ForeignKey("automation_jobs.id"), nullable=False, index=True)
    item_identifier = Column(String(100), nullable=False)  # Ex: "105432"
    status = Column(SQLEnum(ItemStatus), default=ItemStatus.PENDING, nullable=False, index=True)

    # Campos individuais do item (para planilhas heterogêneas com valores por linha)
    description_expected = Column(Text, nullable=True)
    origem = Column(Text, nullable=True)
    ntermo = Column(Text, nullable=True)
    destino = Column(Text, nullable=True)

    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    finished_at = Column(DateTime, nullable=True)

    job = relationship("AutomationJob", back_populates="items")


class JobEvidence(Base):
    """Evidências internas de diagnóstico (captura de tela / snapshot HTML do backend)."""
    __tablename__ = "job_evidences"

    id = Column(Integer, primary_key=True, autoincrement=True)
    job_id = Column(Integer, ForeignKey("automation_jobs.id"), nullable=False, index=True)
    item_identifier = Column(String(100), nullable=True)
    evidence_type = Column(String(50), nullable=False)  # 'screenshot' ou 'html'
    file_path = Column(String(500), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    job = relationship("AutomationJob", back_populates="evidences")
