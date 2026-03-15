"""FastAPI Depends: get_current_user, get_db, etc."""
from typing import Annotated

from fastapi import Depends, Header
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db as _get_db, set_tenant_id
from app.core.security import TokenData, decode_and_validate_token


def get_current_user(
    authorization: Annotated[str | None, Header()] = None,
) -> TokenData:
    """
    Extrai e valida o JWT do header Authorization.
    Define o tenant_id no contexto para multi-tenancy.
    """
    token = authorization or ""
    token_data = decode_and_validate_token(token)
    set_tenant_id(token_data.tenant_id)
    return token_data


def get_db():
    """Proxy para a dependency get_db do core.database."""
    return _get_db()


# Anotações para uso em rotas
CurrentUser = Annotated[TokenData, Depends(get_current_user)]
DbSession = Annotated[AsyncSession, Depends(_get_db)]
