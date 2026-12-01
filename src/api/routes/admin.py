"""
Rotas administrativas: geração e revogação de convites para auto-cadastro web.
"""

from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from src.api.auth import create_invite, require_admin
from src.api.schemas import InviteCreate, InviteResponse
from src.db.models import AppUser, InviteToken
from src.db.session import get_db

router = APIRouter(prefix="/api/admin", tags=["Admin"])


def _to_response(invite: InviteToken, token: str = None) -> InviteResponse:
    """Converte o modelo de convite em resposta, expondo o token apenas na criação."""
    return InviteResponse(
        id=invite.id,
        token=token,
        expires_at=invite.expires_at,
        used_at=invite.used_at,
        max_uses=invite.max_uses,
        uses_count=invite.uses_count,
        revoked=invite.revoked,
        created_at=invite.created_at,
    )


@router.post("/invites", response_model=InviteResponse, status_code=status.HTTP_201_CREATED)
def create_invite_endpoint(
    data: InviteCreate,
    admin: AppUser = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Cria um convite e devolve o token bruto uma única vez."""
    raw_token, invite = create_invite(
        db=db,
        admin_id=admin.id,
        ttl_hours=data.expires_in_hours,
        max_uses=data.max_uses,
    )
    return _to_response(invite, token=raw_token)


@router.get("/invites", response_model=List[InviteResponse])
def list_invites(
    admin: AppUser = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Lista convites existentes sem revelar os tokens."""
    invites = db.query(InviteToken).order_by(InviteToken.id.desc()).all()
    return [_to_response(invite) for invite in invites]


@router.post("/invites/{invite_id}/revoke", response_model=InviteResponse)
def revoke_invite(
    invite_id: int,
    admin: AppUser = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Revoga um convite, impedindo novos cadastros com o token."""
    invite = db.query(InviteToken).filter(InviteToken.id == invite_id).first()
    if not invite:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Convite não encontrado."
        )

    invite.revoked = True
    db.commit()
    db.refresh(invite)
    return _to_response(invite)
