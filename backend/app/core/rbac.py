"""
RBAC: CurrentUser (Pydantic) e dependência require_permission.
Valida JWT RS256 do GamConversao; extrai role e team_id do payload quando presentes.
"""
from collections.abc import AsyncGenerator
from typing import Optional

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import decode_and_validate_token
from app.core.database import set_tenant_id, get_db as _get_db_base

oauth2_scheme = HTTPBearer(auto_error=False)


class CurrentUser(BaseModel):
    user_id: int
    tenant_id: int
    role: str = "corretor"
    team_id: Optional[int] = None
    permissions: list[str] = []
    name: Optional[str] = None  # nome do usuário (do JWT, quando presente)

    class Config:
        frozen = True


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(oauth2_scheme),
) -> CurrentUser:
    """
    Valida JWT RS256 emitido pelo GamConversao.
    Extrai: user_id, tenant_id, role, permissions, team_id.
    Lança HTTPException(401) se inválido ou expirado.
    """
    token = credentials.credentials if credentials else ""
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token não fornecido",
        )
    token_data = decode_and_validate_token(token)
    set_tenant_id(token_data.tenant_id)
    return CurrentUser(
        user_id=token_data.user_id,
        tenant_id=token_data.tenant_id,
        role=token_data.role,
        team_id=token_data.team_id,
        permissions=token_data.permissions,
        name=token_data.name,
    )


async def get_db(user: CurrentUser = Depends(get_current_user)) -> AsyncGenerator[AsyncSession, None]:
    """
    Fornece AsyncSession com tenant_id da sessão preenchido pelo usuário autenticado.
    Garante que get_current_user rode antes, para o tenant estar correto em todas as queries.
    """
    async for session in _get_db_base(user):
        yield session


def require_permission(permission: str):
    """Factory: dependência que exige uma permissão específica."""

    def checker(
        user: CurrentUser = Depends(get_current_user),
    ) -> CurrentUser:
        if permission not in user.permissions:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Permissão insuficiente",
            )
        return user

    return checker


def require_super_admin(
    user: CurrentUser = Depends(get_current_user),
) -> CurrentUser:
    """
    Operações cross-tenant (dashboard SaaS).
    Aceita role super_admin ou permissão explícita 'super_admin' no JWT.
    """
    if user.role == "super_admin" or "super_admin" in user.permissions:
        return user
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Permissão insuficiente",
    )
