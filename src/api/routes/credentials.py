"""
Rotas para cadastro seguro e consulta de credenciais do Governo Digital.
"""

from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from src.db.session import get_db
from src.db.models import UserCredential, AppUser
from src.core.crypto import encrypt_secret
from src.api.schemas import CredentialCreate, CredentialResponse

router = APIRouter(prefix="/api/credentials", tags=["Credentials"])


@router.post("", response_model=CredentialResponse, status_code=status.HTTP_201_CREATED)
def create_or_update_credential(data: CredentialCreate, db: Session = Depends(get_db)):
    """
    Armazena ou atualiza credenciais do Governo Digital de forma criptografada em repouso.
    """
    gov_user = data.gov_username.strip()
    if not gov_user or not data.password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Usuário e senha são obrigatórios."
        )

    # Garante a existência de um usuário base no sistema
    app_user = db.query(AppUser).filter(AppUser.username == gov_user).first()
    if not app_user:
        app_user = AppUser(username=gov_user, name=gov_user)
        db.add(app_user)
        db.flush()

    # Criptografa a senha com AES-GCM / Fernet antes de persistir
    encrypted_pw = encrypt_secret(data.password)

    credential = db.query(UserCredential).filter(
        UserCredential.gov_username == gov_user
    ).first()

    if credential:
        credential.encrypted_password = encrypted_pw
    else:
        credential = UserCredential(
            user_id=app_user.id,
            gov_username=gov_user,
            encrypted_password=encrypted_pw
        )
        db.add(credential)

    db.commit()
    db.refresh(credential)
    return credential


@router.get("", response_model=List[CredentialResponse])
def list_credentials(db: Session = Depends(get_db)):
    """
    Retorna a lista de credenciais cadastradas (sem expor as senhas).
    """
    return db.query(UserCredential).order_by(UserCredential.gov_username.asc()).all()
