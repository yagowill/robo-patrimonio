"""
Configuração do motor e sessões do SQLAlchemy.
"""

from typing import Generator
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import sessionmaker, Session
from src.core.config import DATABASE_URL
from src.db.models import Base

# Configuração do engine para SQLite (check_same_thread=False para multithreading seguro)
connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}

engine = create_engine(
    DATABASE_URL,
    connect_args=connect_args,
    echo=False
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def init_db(target_engine=None):
    """
    Cria as tabelas no banco de dados se não existirem e aplica
    migrações leves de colunas adicionadas em versões anteriores.
    """
    eng = target_engine or engine
    Base.metadata.create_all(bind=eng)

    inspector = inspect(eng)

    # Migração incremental: colunas de autenticação web
    if "app_users" in inspector.get_table_names():
        existing_columns = {col["name"] for col in inspector.get_columns("app_users")}
        new_columns = {
            "password_hash": "TEXT",
            "is_admin": "BOOLEAN DEFAULT 0",
            "is_active": "BOOLEAN DEFAULT 1",
        }
        with eng.begin() as conn:
            for column_name, column_type in new_columns.items():
                if column_name not in existing_columns:
                    conn.execute(text(
                        f"ALTER TABLE app_users ADD COLUMN {column_name} {column_type}"
                    ))
            # Usuários legados (sem senha web) não devem conseguir logar
            conn.execute(text(
                "UPDATE app_users SET is_active = 0 WHERE password_hash IS NULL OR password_hash = ''"
            ))

    # Índices de unicidade para credenciais (um usuário web -> uma conta GovDigital)
    if "user_credentials" in inspector.get_table_names():
        with eng.begin() as conn:
            for index_sql in (
                "CREATE UNIQUE INDEX IF NOT EXISTS uq_user_credentials_user_id "
                "ON user_credentials(user_id)",
                "CREATE UNIQUE INDEX IF NOT EXISTS uq_user_credentials_gov_username "
                "ON user_credentials(gov_username)",
            ):
                try:
                    conn.execute(text(index_sql))
                except Exception:
                    # Bancos legados com duplicatas não quebram a inicialização
                    pass

    # Migração incremental: colunas por item introduzidas com o suporte a planilhas
    if "job_items" in inspector.get_table_names():
        existing_columns = {col["name"] for col in inspector.get_columns("job_items")}
        new_columns = {
            "description_expected": "TEXT",
            "origem": "TEXT",
            "ntermo": "TEXT",
            "destino": "TEXT",
        }
        with eng.begin() as conn:
            for column_name, column_type in new_columns.items():
                if column_name not in existing_columns:
                    conn.execute(text(
                        f"ALTER TABLE job_items ADD COLUMN {column_name} {column_type}"
                    ))


def get_db() -> Generator[Session, None, None]:
    """
    Dependency provider para FastAPI gerando sessões isoladas por request.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
