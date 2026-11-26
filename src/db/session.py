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

    # Migração incremental: colunas por item introduzidas com o suporte a planilhas
    inspector = inspect(eng)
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
