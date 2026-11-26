"""
Configuração do motor e sessões do SQLAlchemy.
"""

from typing import Generator
from sqlalchemy import create_engine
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
    Cria as tabelas no banco de dados se não existirem.
    """
    eng = target_engine or engine
    Base.metadata.create_all(bind=eng)


def get_db() -> Generator[Session, None, None]:
    """
    Dependency provider para FastAPI gerando sessões isoladas por request.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
