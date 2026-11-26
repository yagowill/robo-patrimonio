"""
Configuração global do Pytest com fixtures de banco em memória e TestClient FastAPI.
"""

import os
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from fastapi.testclient import TestClient

# Força chave mestra de teste
os.environ["MASTER_ENCRYPTION_KEY"] = "test_master_encryption_key_32bytes_long!"

import src.db.session as db_session_module
from src.db.models import Base, Orgao, UnidadeLocalizacao
from src.api.main import app
from src.orchestration.lock import session_lock_manager
from src.orchestration.queue import job_queue
from src.automation.mock_client import MockAutomationClient

TEST_DATABASE_URL = "sqlite:///:memory:"


@pytest.fixture(scope="session")
def test_engine():
    """Engine SQLite em memória com StaticPool para compartilhamento entre threads."""
    engine = create_engine(
        TEST_DATABASE_URL,
        connect_args={"check_same_thread": False},
        poolclass=StaticPool
    )
    return engine


@pytest.fixture(scope="function")
def db_session(test_engine, monkeypatch):
    """Sessão transacional limpa a cada teste."""
    Base.metadata.create_all(bind=test_engine)
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)

    # Faz o sessionmaker do módulo apontar para o banco em memória de teste
    monkeypatch.setattr(db_session_module, "engine", test_engine)
    monkeypatch.setattr(db_session_module, "SessionLocal", TestingSessionLocal)

    session = TestingSessionLocal()

    # Seed básico de órgãos e unidades para testes
    session.add_all([
        Orgao(nome="SECRETARIA DE ESTADO DE EDUCACAO"),
        Orgao(nome="SECRETARIA DE SEGURANCA PUBLICA"),
        UnidadeLocalizacao(nome="UNIDADE DE PATRIMONIO"),
        UnidadeLocalizacao(nome="ALMOXARIFADO CENTRAL")
    ])
    session.commit()

    yield session

    session.close()
    Base.metadata.drop_all(bind=test_engine)


@pytest.fixture(scope="function")
def client(db_session):
    """Cliente HTTP de teste FastAPI com injeção de banco isolado e mock client."""
    def override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[db_session_module.get_db] = override_get_db

    # Reseta locks
    session_lock_manager.reset_all()

    # Garante que a fila use o MockAutomationClient durante os testes
    job_queue.stop(wait=True)
    job_queue.set_client_class(MockAutomationClient)
    job_queue.start()

    with TestClient(app) as test_client:
        yield test_client

    job_queue.stop(wait=True)
    session_lock_manager.reset_all()
    app.dependency_overrides.clear()
