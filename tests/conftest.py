"""
Configuração global do Pytest com fixtures de banco em memória, usuários web e TestClient FastAPI.
"""

import os
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from fastapi.testclient import TestClient

# Força chave mestra de teste
os.environ["MASTER_ENCRYPTION_KEY"] = "test_master_encryption_key_32bytes_long!"
os.environ["ADMIN_USERNAME"] = "admin"
os.environ["ADMIN_PASSWORD"] = "admin123"

import src.db.session as db_session_module
from src.db.models import Base, Orgao, UnidadeLocalizacao
from src.api.main import app
from src.api.auth import bootstrap_admin, hash_password
from src.db.models import AppUser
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

    # Usuário administrador e usuário comum para os testes de autenticação
    session.add_all([
        AppUser(
            username="admin",
            name="Administrador",
            password_hash=hash_password("admin123"),
            is_admin=True,
            is_active=True,
        ),
        AppUser(
            username="usuario1",
            name="Usuário Um",
            password_hash=hash_password("senha123"),
            is_admin=False,
            is_active=True,
        ),
        AppUser(
            username="usuario2",
            name="Usuário Dois",
            password_hash=hash_password("senha123"),
            is_admin=False,
            is_active=True,
        ),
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


def login(client, username: str, password: str):
    """Helper para autenticar um usuário no TestClient."""
    res = client.post("/api/auth/login", json={
        "username": username,
        "password": password,
    })
    assert res.status_code == 200, res.text
    return res


@pytest.fixture
def auth_client(client):
    """Cliente autenticado como usuário comum (usuario1), com cookie isolado."""
    test_client = TestClient(app)
    login(test_client, "usuario1", "senha123")
    return test_client


@pytest.fixture
def admin_client(client):
    """Cliente autenticado como administrador, com cookie isolado."""
    test_client = TestClient(app)
    login(test_client, "admin", "admin123")
    return test_client


@pytest.fixture
def second_user_client(client):
    """Segundo cliente autenticado, com cookie isolado para testes de isolamento."""
    test_client = TestClient(app)
    login(test_client, "usuario2", "senha123")
    return test_client
