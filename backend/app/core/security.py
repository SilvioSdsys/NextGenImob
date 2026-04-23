"""Validação JWT RS256 emitido pelo GamConversao."""
import json
from dataclasses import dataclass
from typing import List, Optional

import jwt
from fastapi import HTTPException, status
from jwt.exceptions import InvalidTokenError

from app.core.config import settings


@dataclass
class TokenData:
    """Dados extraídos do payload JWT."""

    sub: str  # email
    tenant_id: int
    permissions: List[str]
    user_id: int
    role: str = "corretor"
    team_id: Optional[int] = None
    name: Optional[str] = None  # nome do usuário (quando presente no JWT)


def _get_public_key():
    """Carrega chave pública PEM do GamConversao."""
    key_str = settings.GAMCONVERSAO_PUBLIC_KEY
    if not key_str or "BEGIN PUBLIC KEY" not in key_str:
        raise ValueError("GAMCONVERSAO_PUBLIC_KEY inválida ou não configurada")
    return key_str.replace("\\n", "\n")


def decode_and_validate_token(token: str) -> TokenData:
    """
    Valida token JWT RS256 e retorna TokenData.
    Lança HTTPException 401 se inválido, expirado ou malformado.
    """
    if not token or not token.strip():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token não fornecido",
        )
    # Bearer prefix
    if token.lower().startswith("bearer "):
        token = token[7:].strip()

    try:
        public_key = _get_public_key()
        payload = jwt.decode(
            token,
            public_key,
            algorithms=["RS256"],
            options={"verify_aud": False, "verify_iss": False},
        )
    except InvalidTokenError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token inválido ou expirado",
        ) from e
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Falha ao validar token",
        ) from e

    try:
        sub = payload.get("sub")
        tenant_id = payload.get("tenant_id")
        permissions = payload.get("permissions") or []
        user_id = payload.get("user_id")
        if sub is None or tenant_id is None or user_id is None:
            raise ValueError("sub, tenant_id ou user_id ausentes no token")
        if not isinstance(permissions, list):
            permissions = list(permissions) if permissions else []
        raw_role = payload.get("role")
        if isinstance(raw_role, list) and raw_role:
            role = str(raw_role[0]).strip()
        elif raw_role is not None:
            role = str(raw_role).strip()
        else:
            role = "corretor"
        team_id = payload.get("team_id")
        if team_id is not None:
            team_id = int(team_id)
        name = payload.get("name") or payload.get("full_name")
        if name is not None:
            name = str(name)
        return TokenData(
            sub=str(sub),
            tenant_id=int(tenant_id),
            permissions=[str(p) for p in permissions],
            user_id=int(user_id),
            role=role,
            team_id=team_id,
            name=name,
        )
    except (TypeError, ValueError) as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Payload do token malformado",
        ) from e
