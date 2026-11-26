"""
Rotas para consulta dos catálogos de Órgãos e Unidades de Localização.
"""

from typing import List
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from src.db.session import get_db
from src.db.models import Orgao, UnidadeLocalizacao
from src.api.schemas import OrgaoResponse, UnidadeResponse

router = APIRouter(prefix="/api/catalog", tags=["Catalog"])


@router.get("/orgaos", response_model=List[OrgaoResponse])
def get_orgaos(db: Session = Depends(get_db)):
    """
    Retorna a lista completa de órgãos de origem ordenados alfabeticamente.
    """
    return db.query(Orgao).order_by(Orgao.nome.asc()).all()


@router.get("/unidades", response_model=List[UnidadeResponse])
def get_unidades(db: Session = Depends(get_db)):
    """
    Retorna a lista completa de unidades de destino ordenadas alfabeticamente.
    """
    return db.query(UnidadeLocalizacao).order_by(UnidadeLocalizacao.nome.asc()).all()
