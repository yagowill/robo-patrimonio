"""
Rotas para cadastro seguro e consulta da credencial do Governo Digital do usuário autenticado.
"""

from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from src.api.auth import get_current_user
from src.db.session import get_db
from src.db.models import AppUser, UserCredential
from src.core.crypto import encrypt_secret
from src.api.schemas import CredentialCreate, CredentialResponse

router = APIRouter(prefix="/api/credentials", tags=["Credentials"])


@router.post("", response_model=CredentialResponse, status_code=status.HTTP_201_CREATED)
def create_or_update_credential(
    data: CredentialCreate,
    current_user: AppUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Armazena ou atualiza a credencial do Governo Digital do usuário web autenticado.
    A credencial é criptografada em repouso e pertence apenas a este usuário.
    """
    gov_user = data.gov_username.strip()
    if not gov_user or not data.password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Usuário e senha são obrigatórios."
        )

    # Uma conta do Governo Digital não pode ser usada por dois usuários web
    existing_by_gov = db.query(UserCredential).filter(
        UserCredential.gov_username == gov_user
    ).first()
    if existing_by_gov and existing_by_gov.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Esta conta do Governo Digital já está vinculada a outro usuário."
        )

    encrypted_pw = encrypt_secret(data.password)

    credential = db.query(UserCredential).filter(
        UserCredential.user_id == current_user.id
    ).first()

    if credential:
        credential.gov_username = gov_user
        credential.encrypted_password = encrypted_pw
    else:
        credential = UserCredential(
            user_id=current_user.id,
            gov_username=gov_user,
            encrypted_password=encrypted_pw,
        )
        db.add(credential)

    db.commit()
    db.refresh(credential)
    return credential


@router.get("", response_model=List[CredentialResponse])
def list_credentials(
    current_user: AppUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Retorna apenas a credencial pertencente ao usuário autenticado (sem expor senhas)."""
    return db.query(UserCredential).filter(
        UserCredential.user_id == current_user.id
    ).order_by(UserCredential.gov_username.asc()).all()


@router.delete("/{credential_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_credential(
    credential_id: int,
    current_user: AppUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Remove apenas uma credencial que pertença ao usuário autenticado."""
    credential = db.query(UserCredential).filter(
        UserCredential.id == credential_id,
        UserCredential.user_id == current_user.id,
    ).first()
    if not credential:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Credencial não encontrada."
        )

    db.delete(credential)
    db.commit()
