"""
Rotas de autenticação web: cadastro com convite, login, logout e usuário atual.
"""

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from src.api.auth import (
    create_session,
    get_current_user,
    hash_password,
    hash_token,
    validate_invite,
    verify_password,
)
from src.api.schemas import (
    LoginRequest,
    RegisterRequest,
    UserResponse,
)
from src.core.config import SESSION_COOKIE_NAME, SESSION_COOKIE_SECURE, SESSION_TTL_HOURS
from src.db.models import AppUser, AuthSession
from src.db.session import get_db

router = APIRouter(prefix="/api/auth", tags=["Auth"])


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def register(data: RegisterRequest, db: Session = Depends(get_db)):
    """
    Cria usuário web a partir de um convite válido gerado pelo administrador.
    """
    username = data.username.strip().lower()
    if not username:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Usuário web inválido."
        )

    if db.query(AppUser).filter(AppUser.username == username).first():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Este usuário web já está cadastrado."
        )

    validate_invite(db, data.token)

    user = AppUser(
        username=username,
        name=data.name or username,
        password_hash=hash_password(data.password),
        is_admin=False,
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@router.post("/login")
def login(data: LoginRequest, response: Response, db: Session = Depends(get_db)):
    """
    Autentica o usuário web e define um cookie de sessão HttpOnly.
    """
    username = data.username.strip().lower()
    user = db.query(AppUser).filter(AppUser.username == username).first()

    if not user or not verify_password(data.password, user.password_hash) or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Usuário ou senha web incorretos."
        )

    raw_token, _ = create_session(db, user.id)

    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=raw_token,
        httponly=True,
        secure=SESSION_COOKIE_SECURE,
        samesite="lax",
        max_age=SESSION_TTL_HOURS * 3600,
        path="/",
    )
    return {"message": "Login realizado com sucesso."}


@router.post("/logout")
def logout(
    request: Request,
    response: Response,
    current_user: AppUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Encerra a sessão atual e remove o cookie do navegador.
    """
    raw_token = request.cookies.get(SESSION_COOKIE_NAME)
    if raw_token:
        session = db.query(AuthSession).filter(
            AuthSession.token_hash == hash_token(raw_token)
        ).first()
        if session:
            session.revoked = True
            db.commit()

    response.delete_cookie(key=SESSION_COOKIE_NAME, path="/")
    return {"message": "Logout realizado com sucesso."}


@router.get("/me", response_model=UserResponse)
def me(current_user: AppUser = Depends(get_current_user)):
    """Retorna os dados do usuário web autenticado."""
    return current_user
