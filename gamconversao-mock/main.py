"""
Mock mínimo do GamConversao para desenvolvimento local.
Roda na porta 8001. Endpoints implementados:
  POST /api/v1/auth/login
  POST /api/v1/auth/refresh
  POST /api/v1/auth/logout
  GET  /api/v1/users/me
  GET  /api/v1/health
  GET  /api/v1/public-key   ← extra: retorna a chave pública para copiar no .env
"""
import uuid
from datetime import datetime, timedelta, timezone

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from fastapi import Body, Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt

from keys import PRIVATE_KEY_PEM, PUBLIC_KEY_PEM

app = FastAPI(title="GamConversao Mock — Dev Only", docs_url="/docs")


class OptionRequestMiddleware(BaseHTTPMiddleware):
    """Responde OPTIONS com 200 antes de qualquer validação (evita 400 no preflight)."""

    async def dispatch(self, request: Request, call_next):
        if request.method == "OPTIONS":
            return Response(status_code=200, headers={
                "Access-Control-Allow-Origin": "*",
                "Access-Control-Allow-Methods": "GET, POST, PUT, DELETE, OPTIONS",
                "Access-Control-Allow-Headers": "*",
                "Access-Control-Max-Age": "86400",
            })
        return await call_next(request)


app.add_middleware(OptionRequestMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ──────────────────────────────────────────────────────────────────────────────
# USUÁRIOS HARDCODED
# IDs 1–6 são os mesmos usados no seed_dev.py como owner_id / created_by
# ──────────────────────────────────────────────────────────────────────────────
USERS_DB: dict[str, dict] = {
    "admin@nextgen.dev": {
        "id": 1,
        "tenant_id": 1,
        "full_name": "Admin NextGen",
        "password": "admin123",
        "roles": ["admin"],
        "team_id": None,
        "permissions": [
            "leads:create",
            "leads:read",
            "leads:update",
            "leads:delete",
            "leads:export",
            "leads:reassign",
            "users:read",
            "users:create",
            "users:update",
        ],
        "is_active": True,
    },
    "gerente@nextgen.dev": {
        "id": 2,
        "tenant_id": 1,
        "full_name": "Gerente Silva",
        "password": "gerente123",
        "roles": ["manager"],
        "team_id": 1,
        "permissions": [
            "leads:create",
            "leads:read",
            "leads:update",
            "leads:export",
            "leads:reassign",
            "users:read",
        ],
        "is_active": True,
    },
    "corretor1@nextgen.dev": {
        "id": 3,
        "tenant_id": 1,
        "full_name": "Carlos Corretor",
        "password": "corretor123",
        "roles": ["broker"],
        "team_id": 1,
        "permissions": ["leads:create", "leads:read", "leads:update"],
        "is_active": True,
    },
    "corretor2@nextgen.dev": {
        "id": 4,
        "tenant_id": 1,
        "full_name": "Ana Corretora",
        "password": "corretor123",
        "roles": ["broker"],
        "team_id": 1,
        "permissions": ["leads:create", "leads:read", "leads:update"],
        "is_active": True,
    },
    "corretor3@nextgen.dev": {
        "id": 5,
        "tenant_id": 1,
        "full_name": "João Corretor",
        "password": "corretor123",
        "roles": ["broker"],
        "team_id": 1,
        "permissions": ["leads:create", "leads:read", "leads:update"],
        "is_active": True,
    },
    "corretor4@nextgen.dev": {
        "id": 6,
        "tenant_id": 1,
        "full_name": "Maria Corretora",
        "password": "corretor123",
        "roles": ["broker"],
        "team_id": 1,
        "permissions": ["leads:create", "leads:read", "leads:update"],
        "is_active": True,
    },
}

# Refresh tokens em memória (suficiente para dev — reseta ao reiniciar o mock)
_refresh_tokens: dict[str, str] = {}  # token → email


def _make_access_token(user: dict) -> str:
    now = datetime.now(timezone.utc)
    return jwt.encode(
        {
            "sub": user["full_name"],
            "jti": str(uuid.uuid4()),
            "tenant_id": user["tenant_id"],
            "user_id": user["id"],
            "role": user["roles"][0],
            "team_id": user["team_id"],
            "permissions": user["permissions"],
            "type": "access",
            "iss": "gamconversao-mock",
            "iat": now,
            # 60 min em dev (15 min em produção) — evita refresh frequente durante testes
            "exp": now + timedelta(minutes=60),
        },
        PRIVATE_KEY_PEM,
        algorithm="RS256",
    )


def _make_refresh_token(email: str) -> str:
    token = str(uuid.uuid4())
    _refresh_tokens[token] = email
    return token


@app.options("/api/v1/auth/login")
@app.options("/api/v1/auth/refresh")
@app.options("/api/v1/auth/logout")
async def auth_options():
    """Responde ao preflight CORS (OPTIONS) com 200."""
    return {}

@app.post("/api/v1/auth/login")
async def login(body: dict = Body(default_factory=dict)):
    """Body: { "email": "...", "password": "..." }"""
    email = body.get("email", "").lower().strip()
    user = USERS_DB.get(email)
    if not user or user["password"] != body.get("password") or not user["is_active"]:
        raise HTTPException(401, detail={"error": "invalid_credentials"})
    return {
        "access_token": _make_access_token(user),
        "refresh_token": _make_refresh_token(email),
        "token_type": "bearer",
        "user": {
            "id": user["id"],
            "user_id": user["id"],
            "email": email,
            "full_name": user["full_name"],
            "tenant_id": user["tenant_id"],
            "roles": user["roles"],
            "permissions": user["permissions"],
            "team_id": user["team_id"],
        },
    }


@app.post("/api/v1/auth/refresh")
async def refresh(body: dict = Body(default_factory=dict)):
    """Body: { "refresh_token": "..." } — rotaciona o refresh token."""
    email = _refresh_tokens.pop(body.get("refresh_token", ""), None)
    if not email:
        raise HTTPException(401, detail={"error": "invalid_refresh_token"})
    user = USERS_DB[email]
    return {
        "access_token": _make_access_token(user),
        "refresh_token": _make_refresh_token(email),
        "token_type": "bearer",
        "user": {
            "id": user["id"],
            "user_id": user["id"],
            "email": email,
            "tenant_id": user["tenant_id"],
            "permissions": user["permissions"],
        },
    }


@app.post("/api/v1/auth/logout")
async def logout(body: dict = Body(default_factory=dict)):
    _refresh_tokens.pop(body.get("refresh_token", ""), None)
    return {"detail": "logged_out"}


oauth2 = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")


def _current_user(token: str = Depends(oauth2)) -> dict:
    try:
        payload = jwt.decode(token, PUBLIC_KEY_PEM, algorithms=["RS256"])
        for user in USERS_DB.values():
            if user["full_name"] == payload.get("sub") or user["id"] == payload.get("user_id"):
                return user
    except JWTError:
        pass
    raise HTTPException(401)


@app.get("/api/v1/users/me")
async def users_me(user: dict = Depends(_current_user)):
    return {k: v for k, v in user.items() if k != "password"}


@app.get("/api/v1/public-key")
async def public_key_endpoint():
    """Retorna a chave pública para facilitar cópia no backend/.env"""
    return {
        "public_key": PUBLIC_KEY_PEM.decode(),
        "hint": "Cole o valor de 'public_key' em backend/.env como GAMCONVERSAO_PUBLIC_KEY",
    }


@app.get("/api/v1/health")
async def health():
    return {"status": "ok", "service": "gamconversao-mock"}
