"""
Autenticação web, convites e sessões.

A identidade da aplicação web é independente da conta do Governo Digital:
cada pessoa possui usuário/senha web próprios e, somente após autenticada,
pode salvar e usar a sua credencial criptografada do Governo Digital.
"""

import hashlib
import hmac
import secrets
from datetime import datetime, timedelta
from typing import Optional, Tuple

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError
from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from src.core.config import (
    ADMIN_PASSWORD,
    ADMIN_USERNAME,
    INVITE_TTL_HOURS,
    SESSION_COOKIE_NAME,
    SESSION_TTL_HOURS,
)
from src.db.models import AppUser, AuthSession, InviteToken
from src.db.session import get_db

_password_hasher = PasswordHasher()


def hash_password(password: str) -> str:
    """Gera o hash Argon2 de uma senha web."""
    return _password_hasher.hash(password)


def verify_password(password: str, password_hash: Optional[str]) -> bool:
    """Verifica a senha web contra o hash armazenado."""
    if not password_hash:
        return False
    try:
        return _password_hasher.verify(password_hash, password)
    except (VerifyMismatchError, InvalidHashError):
        return False


def generate_token() -> str:
    """Gera um token aleatório criptograficamente seguro."""
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    """Gera o hash SHA-256 de um token (nunca persistimos o token bruto)."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def tokens_match(raw_token: str, token_hash: str) -> bool:
    """Comparação em tempo constante entre token informado e hash armazenado."""
    return hmac.compare_digest(hash_token(raw_token), token_hash)


def bootstrap_admin() -> None:
    """
    Cria/atualiza o administrador inicial a partir das variáveis de ambiente.
    Chamado no startup da aplicação de forma idempotente.
    """
    if not ADMIN_USERNAME or not ADMIN_PASSWORD:
        return

    db = next(get_db())
    try:
        admin = db.query(AppUser).filter(AppUser.username == ADMIN_USERNAME).first()
        if not admin:
            admin = AppUser(username=ADMIN_USERNAME, name="Administrador")
            db.add(admin)

        admin.password_hash = hash_password(ADMIN_PASSWORD)
        admin.is_admin = True
        admin.is_active = True
        db.commit()
    finally:
        db.close()


def create_session(db: Session, user_id: int) -> Tuple[str, AuthSession]:
    """Cria uma sessão autenticada e retorna (token_bruto, registro)."""
    raw_token = generate_token()
    session = AuthSession(
        user_id=user_id,
        token_hash=hash_token(raw_token),
        expires_at=datetime.utcnow() + timedelta(hours=SESSION_TTL_HOURS),
    )
    db.add(session)
    db.commit()
    db.refresh(session)
    return raw_token, session


def get_current_user(request: Request, db: Session = Depends(get_db)) -> AppUser:
    """Dependency que exige sessão web válida."""
    raw_token = request.cookies.get(SESSION_COOKIE_NAME)
    if not raw_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Autenticação necessária."
        )

    session = db.query(AuthSession).filter(
        AuthSession.token_hash == hash_token(raw_token),
        AuthSession.revoked.is_(False),
        AuthSession.expires_at > datetime.utcnow(),
    ).first()

    if not session:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Sessão inválida ou expirada."
        )

    user = db.query(AppUser).filter(AppUser.id == session.user_id).first()
    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Usuário inativo ou inexistente."
        )

    return user


def require_admin(current_user: AppUser = Depends(get_current_user)) -> AppUser:
    """Dependency que exige permissão de administrador."""
    if not current_user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Acesso restrito ao administrador."
        )
    return current_user


def create_invite(
    db: Session,
    admin_id: int,
    ttl_hours: Optional[int] = None,
    max_uses: int = 1,
) -> Tuple[str, InviteToken]:
    """Cria um convite e retorna (token_bruto, registro)."""
    raw_token = generate_token()
    invite = InviteToken(
        token_hash=hash_token(raw_token),
        created_by_admin_id=admin_id,
        expires_at=datetime.utcnow() + timedelta(hours=ttl_hours or INVITE_TTL_HOURS),
        max_uses=max(1, max_uses),
    )
    db.add(invite)
    db.commit()
    db.refresh(invite)
    return raw_token, invite


def validate_invite(db: Session, raw_token: str) -> InviteToken:
    """Valida token de convite e o marca como consumido."""
    invite = db.query(InviteToken).filter(
        InviteToken.token_hash == hash_token(raw_token)
    ).first()

    if (
        not invite
        or invite.revoked
        or invite.expires_at <= datetime.utcnow()
        or invite.uses_count >= invite.max_uses
        or invite.used_at is not None
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Convite inválido, expirado ou já utilizado."
        )

    invite.uses_count += 1
    invite.used_at = datetime.utcnow()
    db.commit()
    db.refresh(invite)
    return invite
