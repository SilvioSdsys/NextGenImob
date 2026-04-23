"""
GamConversao Mock para desenvolvimento local.
API: /api/v1/* (auth, users CRUD, roles, permissions, audit, sessions, analytics).
SPA: após `frontend/npm run build`, rotas /users, /roles, … servem o React (dist/).
Sem dist, fallback para static/admin-embed.html.
"""
import pathlib
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

import httpx
from fastapi import Body, Depends, FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse
from starlette.responses import Response
from fastapi.staticfiles import StaticFiles
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt

from keys import PRIVATE_KEY_PEM, PUBLIC_KEY_PEM

app = FastAPI(title="GamConversao Mock — Dev Only", docs_url="/docs")

_STATIC_DIR = pathlib.Path(__file__).resolve().parent / "static"
_DIST_DIR = pathlib.Path(__file__).resolve().parent / "frontend" / "dist"

if _STATIC_DIR.is_dir():
    app.mount("/static", StaticFiles(directory=str(_STATIC_DIR)), name="static")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:5174",
        "http://127.0.0.1:5174",
        "http://localhost:8001",
        "http://127.0.0.1:8001",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# USUÁRIOS HARDCODED (IDs 1–6 usados no seed_dev)
USERS_DB: dict[str, dict] = {
    "admin@nextgen.dev": {
        "id": 1,
        "tenant_id": 1,
        "full_name": "Admin NextGen",
        "password": "admin123",
        "roles": ["admin"],
        "team_id": None,
        "is_active": True,
        "permissions": [
            # Leads
            "leads:create",
            "leads:read",
            "leads:update",
            "leads:delete",
            "leads:export",
            "leads:reassign",
            # Inventory
            "inventory:read",
            "inventory:reserve",
            "inventory:release",
            "inventory:manage_price",
            # Proposals
            "proposals:create",
            "proposals:read",
            "proposals:approve",
            "proposals:reject",
            # Contracts
            "contracts:generate",
            "contracts:read",
            "contracts:sign_request",
            # Customers
            "customers:read",
            "customers:portal_manage",
            # Analytics
            "analytics:read",
            "analytics:export",
            "analytics:global",
            # Billing
            "billing:read",
            "billing:manage",
            # WhatsApp
            "whatsapp:send",
            "whatsapp:read_all",
            # Gamification
            "gamification:read",
            "gamification:manage",
            # Users
            "users:read",
            "users:create",
            "users:update",
            # Painel admin embed (NextGen) — catálogo alinhado ao produto GamConversao
            "roles:read",
            "permissions:read",
            "audit:read",
            "sessions:read",
            # Audit
            "audit_imob:read",
        ],
    },
    "gerente@nextgen.dev": {
        "id": 2,
        "tenant_id": 1,
        "full_name": "Gerente Silva",
        "password": "gerente123",
        "roles": ["manager"],
        "team_id": 1,
        "is_active": True,
        "permissions": [
            # Leads
            "leads:create",
            "leads:read",
            "leads:update",
            "leads:export",
            "leads:reassign",
            # Inventory
            "inventory:read",
            "inventory:reserve",
            "inventory:release",
            # inventory:manage_price — apenas Admin (importar tabela Excel)
            # Proposals
            "proposals:create",
            "proposals:read",
            "proposals:approve",
            "proposals:reject",
            # Contracts
            "contracts:generate",
            "contracts:read",
            "contracts:sign_request",
            # Customers
            "customers:read",
            "customers:portal_manage",
            # Analytics
            "analytics:read",
            "analytics:export",
            # WhatsApp
            "whatsapp:send",
            "whatsapp:read_all",
            # Gamification
            "gamification:read",
            "gamification:manage",
            # Users
            "users:read",
        ],
    },
    "corretor1@nextgen.dev": {
        "id": 3,
        "tenant_id": 1,
        "full_name": "Corretor Um",
        "password": "corretor123",
        "roles": ["broker"],
        "team_id": 1,
        "is_active": True,
        "permissions": [
            "leads:create",
            "leads:read",
            "leads:update",
            "inventory:read",
            "inventory:reserve",
            "proposals:create",
            "proposals:read",
            "contracts:read",
            "whatsapp:send",
            "gamification:read",
        ],
    },
    "corretor2@nextgen.dev": {
        "id": 4,
        "tenant_id": 1,
        "full_name": "Corretor Dois",
        "password": "corretor123",
        "roles": ["broker"],
        "team_id": 1,
        "is_active": True,
        "permissions": [
            "leads:create",
            "leads:read",
            "leads:update",
            "inventory:read",
            "inventory:reserve",
            "proposals:create",
            "proposals:read",
            "contracts:read",
            "whatsapp:send",
            "gamification:read",
        ],
    },
    "corretor3@nextgen.dev": {
        "id": 5,
        "tenant_id": 1,
        "full_name": "Corretor Três",
        "password": "corretor123",
        "roles": ["broker"],
        "team_id": 1,
        "is_active": True,
        "permissions": [
            "leads:create",
            "leads:read",
            "leads:update",
            "inventory:read",
            "inventory:reserve",
            "proposals:create",
            "proposals:read",
            "contracts:read",
            "whatsapp:send",
            "gamification:read",
        ],
    },
    "corretor4@nextgen.dev": {
        "id": 6,
        "tenant_id": 1,
        "full_name": "Corretor Quatro",
        "password": "corretor123",
        "roles": ["broker"],
        "team_id": 1,
        "is_active": True,
        "permissions": [
            "leads:create",
            "leads:read",
            "leads:update",
            "inventory:read",
            "inventory:reserve",
            "proposals:create",
            "proposals:read",
            "contracts:read",
            "whatsapp:send",
            "gamification:read",
        ],
    },
}

USER_PROFILE_DEFAULTS: dict[str, Any] = {
    # Dados pessoais
    "data_nascimento": None,
    "cpf": None,
    "rg": None,
    "rg_orgao_emissor": None,
    "rg_uf": None,
    "rg_data_emissao": None,
    # Dados profissionais
    "creci": None,
    "creci_uf": None,
    "creci_validade": None,
    # Contato
    "telefone_celular": None,
    "telefone_comercial": None,
    "whatsapp": None,
    # Endereço
    "cep": None,
    "logradouro": None,
    "numero": None,
    "complemento": None,
    "bairro": None,
    "cidade": None,
    "uf": None,
}

ADMIN_USER_EDITABLE_FIELDS = [
    "full_name",
    "data_nascimento",
    "cpf",
    "rg",
    "rg_orgao_emissor",
    "rg_uf",
    "rg_data_emissao",
    "creci",
    "creci_uf",
    "creci_validade",
    "telefone_celular",
    "telefone_comercial",
    "whatsapp",
    "cep",
    "logradouro",
    "numero",
    "complemento",
    "bairro",
    "cidade",
    "uf",
]

for _email, _user in USERS_DB.items():
    _user.setdefault("email", _email)
    _user.setdefault("created_at", datetime.now(timezone.utc).isoformat())
    for _k, _v in USER_PROFILE_DEFAULTS.items():
        _user.setdefault(_k, _v)

_refresh_tokens: dict[str, str] = {}
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login", auto_error=False)

AUDIT_LOGS: list[dict[str, Any]] = []
MOCK_SESSIONS: list[dict[str, Any]] = []
_AUDIT_SEQ = 0
MFA_BY_USER_ID: dict[int, bool] = {}

GAM_PERMISSIONS_CATALOG: list[dict[str, str]] = [
    {"resource": "users", "action": "read", "description": "Listar e ver usuários"},
    {"resource": "users", "action": "create", "description": "Criar usuários"},
    {"resource": "users", "action": "update", "description": "Editar / desativar usuários"},
    {"resource": "roles", "action": "read", "description": "Ver papéis"},
    {"resource": "permissions", "action": "read", "description": "Ver catálogo de permissões"},
    {"resource": "audit", "action": "read", "description": "Ver audit log e analytics de acesso"},
    {"resource": "sessions", "action": "read", "description": "Ver e revogar sessões"},
    {"resource": "leads", "action": "read", "description": "Leads — leitura"},
    {"resource": "leads", "action": "create", "description": "Leads — criação"},
]

ROLE_DEFS: list[dict[str, Any]] = [
    {
        "id": 1,
        "name": "admin",
        "description": "Administrador completo do tenant",
        "permissions": [f"{p['resource']}:{p['action']}" for p in GAM_PERMISSIONS_CATALOG],
    },
    {
        "id": 2,
        "name": "manager",
        "description": "Gerente de equipe",
        "permissions": ["leads:read", "leads:create", "users:read"],
    },
    {
        "id": 3,
        "name": "broker",
        "description": "Corretor",
        "permissions": ["leads:read", "leads:create"],
    },
    {
        "id": 4,
        "name": "super_admin",
        "description": "Super administrador (mock)",
        "permissions": [f"{p['resource']}:{p['action']}" for p in GAM_PERMISSIONS_CATALOG],
    },
]

PERMS_BY_ROLE_NAME: dict[str, list[str]] = {
    "admin": USERS_DB["admin@nextgen.dev"]["permissions"],
    "manager": USERS_DB["gerente@nextgen.dev"]["permissions"],
    "broker": USERS_DB["corretor1@nextgen.dev"]["permissions"],
    "super_admin": USERS_DB["admin@nextgen.dev"]["permissions"],
}


def _audit(action: str, actor_id: int | None, detail: dict[str, Any]) -> None:
    global _AUDIT_SEQ
    _AUDIT_SEQ += 1
    AUDIT_LOGS.insert(
        0,
        {
            "id": _AUDIT_SEQ,
            "action": action,
            "actor_user_id": actor_id,
            "detail": detail,
            "created_at": datetime.now(timezone.utc).isoformat(),
        },
    )


def _decode_token(token: str | None) -> dict[str, Any]:
    if not token:
        raise HTTPException(status_code=401, detail={"error": "not_authenticated"})
    try:
        return jwt.decode(token, PUBLIC_KEY_PEM, algorithms=["RS256"])
    except JWTError:
        raise HTTPException(status_code=401, detail={"error": "invalid_token"})


def verify_token(token: str = Depends(oauth2_scheme)) -> dict[str, Any]:
    payload = _decode_token(token)
    return {
        "user_id": payload.get("user_id"),
        "tenant_id": payload.get("tenant_id"),
        "role": payload.get("role"),
        "permissions": payload.get("permissions", []),
        "token": token,
    }


def _user_record_from_token(token: str | None) -> tuple[str, dict[str, Any]]:
    payload = _decode_token(token)
    uid = payload.get("user_id")
    for email, u in USERS_DB.items():
        if u["id"] == uid:
            return email, u
    raise HTTPException(status_code=401, detail={"error": "unknown_user"})


def _primary_role(user: dict[str, Any]) -> str:
    roles = user.get("roles") or []
    return roles[0] if roles else "broker"


def _require_roles(user: dict[str, Any], allowed: set[str]) -> None:
    if _primary_role(user) not in allowed:
        raise HTTPException(status_code=403, detail={"error": "forbidden"})


def _require_perm(user: dict[str, Any], perm: str) -> None:
    perms = user.get("permissions") or []
    if perm not in perms:
        raise HTTPException(status_code=403, detail={"error": "missing_permission"})


def _public_user(email: str, user: dict[str, Any]) -> dict[str, Any]:
    payload = {k: v for k, v in user.items() if k != "password"}
    payload["email"] = email
    payload["profile"] = {k: payload.get(k) for k in USER_PROFILE_DEFAULTS.keys()}
    return payload


def _make_access_token(user: dict) -> str:
    now = datetime.now(timezone.utc)
    payload = {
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
        "exp": now + timedelta(minutes=60),
    }
    return jwt.encode(payload, PRIVATE_KEY_PEM, algorithm="RS256")


def _make_refresh_token(email: str) -> str:
    token = str(uuid.uuid4())
    _refresh_tokens[token] = email
    return token


@app.post("/api/v1/auth/login")
async def login(request: Request, body: dict = Body(default_factory=dict)):
    email = body.get("email", "").lower().strip()
    user = USERS_DB.get(email)
    if not user or user["password"] != body.get("password") or not user["is_active"]:
        raise HTTPException(status_code=401, detail={"error": "invalid_credentials"})
    sid = str(uuid.uuid4())
    client_host = request.client.host if request.client else "0.0.0.0"
    MOCK_SESSIONS.append(
        {
            "id": sid,
            "user_id": user["id"],
            "email": email,
            "ip": client_host,
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
    )
    _audit("auth.login", user["id"], {"email": email, "session_id": sid})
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
    token = body.get("refresh_token", "")
    email = _refresh_tokens.pop(token, None)
    if not email or email not in USERS_DB:
        raise HTTPException(status_code=401, detail={"error": "invalid_refresh_token"})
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
    token = body.get("refresh_token")
    if token and token in _refresh_tokens:
        _refresh_tokens.pop(token, None)
    return {"status": "ok"}


@app.get("/api/v1/users/me")
async def users_me(current: dict = Depends(verify_token)):
    user_id = current.get("user_id")
    for email, u in USERS_DB.items():
        if u["id"] == user_id:
            data = _public_user(email, u)
            data["mfa_enabled"] = MFA_BY_USER_ID.get(u["id"], False)
            return data
    raise HTTPException(status_code=404, detail="Usuário não encontrado")


@app.patch("/api/v1/users/me")
async def patch_me(body: dict = Body(default_factory=dict), current: dict = Depends(verify_token)):
    user_id = current.get("user_id")
    editable = [
        "full_name",
        "data_nascimento",
        "cpf",
        "rg",
        "rg_orgao_emissor",
        "rg_uf",
        "rg_data_emissao",
        "creci",
        "creci_uf",
        "creci_validade",
        "telefone_celular",
        "telefone_comercial",
        "whatsapp",
        "cep",
        "logradouro",
        "numero",
        "complemento",
        "bairro",
        "cidade",
        "uf",
    ]
    for email, user in USERS_DB.items():
        if user["id"] != user_id:
            continue
        changed: dict[str, Any] = {}
        for field in editable:
            if field in body:
                value = body.get(field)
                user[field] = value if value not in ("",) else None
                changed[field] = user[field]
        _audit("user.profile_update", user["id"], {"email": email, **changed})
        return _public_user(email, user)
    raise HTTPException(status_code=404, detail="Usuário não encontrado")


@app.patch("/api/v1/users/me/password")
async def change_password_me(body: dict = Body(default_factory=dict), current: dict = Depends(verify_token)):
    user_id = current.get("user_id")
    for email, user in USERS_DB.items():
        if user["id"] != user_id:
            continue
        if not body.get("current_password"):
            raise HTTPException(status_code=400, detail="Senha atual incorreta")
        if not body.get("new_password") or len(str(body["new_password"])) < 8:
            raise HTTPException(status_code=400, detail="Nova senha deve ter no mínimo 8 caracteres")
        user["password"] = str(body["new_password"])
        user["_password_updated_at"] = datetime.now(timezone.utc).isoformat()
        _audit("user.password_change", user["id"], {"email": email})
        return {"message": "Senha alterada com sucesso"}
    raise HTTPException(status_code=404, detail="Usuário não encontrado")


@app.post("/api/v1/users/me/change-password")
async def change_password_me_legacy(token: str = Depends(oauth2_scheme), body: dict = Body(default_factory=dict)):
    # Compatibilidade com clientes antigos do mock.
    _, u = _user_record_from_token(token)
    return await change_password_me(body=body, current={"user_id": u["id"]})


@app.get("/api/v1/cep/{cep}")
async def buscar_cep(cep: str, current: dict = Depends(verify_token)):
    _ = current
    cep_limpo = "".join(filter(str.isdigit, cep))
    if len(cep_limpo) != 8:
        raise HTTPException(status_code=400, detail="CEP inválido")
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            res = await client.get(f"https://viacep.com.br/ws/{cep_limpo}/json/")
            data = res.json()
            if data.get("erro"):
                raise HTTPException(status_code=404, detail="CEP não encontrado")
            return {
                "cep": data.get("cep"),
                "logradouro": data.get("logradouro"),
                "bairro": data.get("bairro"),
                "cidade": data.get("localidade"),
                "uf": data.get("uf"),
            }
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=503, detail="Serviço de CEP indisponível")


@app.post("/api/v1/users/me/mfa")
async def mfa_me(token: str = Depends(oauth2_scheme), body: dict = Body(default_factory=dict)):
    _, u = _user_record_from_token(token)
    enabled = bool(body.get("enabled"))
    MFA_BY_USER_ID[u["id"]] = enabled
    _audit("user.mfa", u["id"], {"enabled": enabled})
    return {"mfa_enabled": enabled}


@app.get("/api/v1/users")
async def list_tenant_users(
    token: str = Depends(oauth2_scheme),
    pipeline: bool = Query(False),
):
    """
    - ?pipeline=true — apenas corretores (filtro Responsável / pipeline no NextGen).
    - Sem pipeline — admin/super_admin: todos os usuários do tenant; manager: só corretores.
    """
    _, actor = _user_record_from_token(token)
    pr = _primary_role(actor)
    if pr not in ("admin", "manager", "super_admin"):
        raise HTTPException(status_code=403, detail={"error": "forbidden"})
    tenant_id = actor.get("tenant_id")

    def broker_rows() -> list[dict]:
        out: list[dict] = []
        for email, u in USERS_DB.items():
            if u.get("tenant_id") != tenant_id:
                continue
            if "broker" not in u.get("roles", []):
                continue
            out.append(
                {
                    "id": u["id"],
                    "full_name": u["full_name"],
                    "email": email,
                    "roles": u["roles"],
                }
            )
        out.sort(key=lambda x: (x.get("full_name") or "").lower())
        return out

    if pipeline or pr == "manager":
        return broker_rows()

    _require_perm(actor, "users:read")
    out_full: list[dict] = []
    for email, u in USERS_DB.items():
        if u.get("tenant_id") != tenant_id:
            continue
        payload = {
            "id": u["id"],
            "full_name": u["full_name"],
            "email": email,
            "roles": u["roles"],
            "is_active": u.get("is_active", True),
            "tenant_id": u.get("tenant_id"),
            "created_at": u.get("created_at"),
        }
        for field in USER_PROFILE_DEFAULTS.keys():
            payload[field] = u.get(field)
        out_full.append(payload)
    out_full.sort(key=lambda x: (x.get("full_name") or "").lower())
    return out_full


@app.post("/api/v1/users", status_code=201)
async def create_user(token: str = Depends(oauth2_scheme), body: dict = Body(default_factory=dict)):
    actor = _user_record_from_token(token)[1]
    _require_roles(actor, {"admin", "super_admin"})
    _require_perm(actor, "users:create")
    email = str(body.get("email", "")).lower().strip()
    full_name = str(body.get("full_name", "")).strip()
    password = body.get("password", "")
    role = str(body.get("role", "broker")).strip()
    if not email or not full_name or not password:
        raise HTTPException(status_code=400, detail="Campos obrigatórios")
    if email in USERS_DB:
        raise HTTPException(status_code=409, detail="E-mail já cadastrado")
    if role not in PERMS_BY_ROLE_NAME:
        raise HTTPException(status_code=400, detail="Perfil inválido")
    next_id = max(u["id"] for u in USERS_DB.values()) + 1
    user_data = {
        "id": next_id,
        "tenant_id": actor["tenant_id"],
        "email": email,
        "full_name": full_name,
        "password": str(password),
        "roles": [role],
        "team_id": 1,
        "is_active": True,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "permissions": list(PERMS_BY_ROLE_NAME[role]),
        **{k: v for k, v in USER_PROFILE_DEFAULTS.items()},
    }
    for field in ADMIN_USER_EDITABLE_FIELDS:
        if field in body:
            value = body.get(field)
            user_data[field] = value if value not in ("",) else None
    USERS_DB[email] = user_data
    _audit("user.create", actor["id"], {"email": email, "role": role, "target_id": next_id})
    return {"id": next_id, "email": email}


@app.patch("/api/v1/users/{user_id}")
async def update_user(user_id: int, token: str = Depends(oauth2_scheme), body: dict = Body(default_factory=dict)):
    actor = _user_record_from_token(token)[1]
    _require_roles(actor, {"admin", "super_admin"})
    _require_perm(actor, "users:update")
    target_email: str | None = None
    target: dict[str, Any] | None = None
    for em, u in USERS_DB.items():
        if u["id"] == user_id:
            target_email, target = em, u
            break
    if not target or not target_email:
        raise HTTPException(status_code=404, detail="Usuário não encontrado")
    if target.get("tenant_id") != actor.get("tenant_id"):
        raise HTTPException(status_code=403, detail="forbidden")
    new_email = body.get("email")
    if isinstance(new_email, str) and new_email.strip():
        ne = new_email.lower().strip()
        if ne != target_email and ne in USERS_DB:
            raise HTTPException(status_code=409, detail="E-mail já cadastrado")
        if ne != target_email:
            USERS_DB[ne] = target
            del USERS_DB[target_email]
            target_email = ne
    if isinstance(body.get("full_name"), str) and body["full_name"].strip():
        target["full_name"] = body["full_name"].strip()
    if isinstance(body.get("role"), str) and body["role"] in PERMS_BY_ROLE_NAME:
        target["roles"] = [body["role"]]
        target["permissions"] = list(PERMS_BY_ROLE_NAME[body["role"]])
    for field in ADMIN_USER_EDITABLE_FIELDS:
        if field in body:
            value = body.get(field)
            target[field] = value if value not in ("",) else None
    if target_email:
        target["email"] = target_email
    _audit("user.update", actor["id"], {"target_id": user_id, "email": target_email})
    return {"status": "ok"}


@app.delete("/api/v1/users/{user_id}", status_code=204)
async def deactivate_user(user_id: int, token: str = Depends(oauth2_scheme)):
    actor = _user_record_from_token(token)[1]
    _require_roles(actor, {"admin", "super_admin"})
    _require_perm(actor, "users:update")
    if user_id == actor["id"]:
        raise HTTPException(status_code=400, detail="Não é possível desativar a si mesmo")
    for em, u in USERS_DB.items():
        if u["id"] == user_id:
            if u.get("tenant_id") != actor.get("tenant_id"):
                raise HTTPException(status_code=403, detail="forbidden")
            u["is_active"] = False
            _audit("user.deactivate", actor["id"], {"target_id": user_id, "email": em})
            return Response(status_code=204)
    raise HTTPException(status_code=404, detail="Usuário não encontrado")


@app.post("/api/v1/users/{user_id}/reset-password")
async def reset_password(user_id: int, token: str = Depends(oauth2_scheme)):
    actor = _user_record_from_token(token)[1]
    _require_roles(actor, {"admin", "super_admin"})
    _require_perm(actor, "users:update")
    for em, u in USERS_DB.items():
        if u["id"] == user_id and u.get("tenant_id") == actor.get("tenant_id"):
            _audit("user.reset_password", actor["id"], {"target_id": user_id, "email": em})
            return {"message": "Link de reset enviado (mock)"}
    raise HTTPException(status_code=404, detail="Usuário não encontrado")


@app.get("/api/v1/roles")
async def list_roles(token: str = Depends(oauth2_scheme)):
    actor = _user_record_from_token(token)[1]
    _require_perm(actor, "roles:read")
    return ROLE_DEFS


@app.get("/api/v1/permissions")
async def list_permissions(token: str = Depends(oauth2_scheme)):
    actor = _user_record_from_token(token)[1]
    _require_perm(actor, "permissions:read")
    return {"items": GAM_PERMISSIONS_CATALOG}


@app.get("/api/v1/audit-logs")
async def list_audit_logs(token: str = Depends(oauth2_scheme), limit: int = Query(100, ge=1, le=500)):
    actor = _user_record_from_token(token)[1]
    _require_perm(actor, "audit:read")
    items = AUDIT_LOGS[:limit]
    return {"items": items, "total": len(AUDIT_LOGS)}


@app.get("/api/v1/sessions/all")
async def list_all_sessions(token: str = Depends(oauth2_scheme)):
    actor = _user_record_from_token(token)[1]
    _require_perm(actor, "sessions:read")
    return {"items": MOCK_SESSIONS, "total": len(MOCK_SESSIONS)}


@app.post("/api/v1/sessions/{session_id}/revoke")
async def revoke_session(session_id: str, token: str = Depends(oauth2_scheme)):
    actor = _user_record_from_token(token)[1]
    _require_perm(actor, "sessions:read")
    global MOCK_SESSIONS
    before = len(MOCK_SESSIONS)
    MOCK_SESSIONS = [s for s in MOCK_SESSIONS if s.get("id") != session_id]
    if len(MOCK_SESSIONS) == before:
        raise HTTPException(status_code=404, detail="Sessão não encontrada")
    _audit("session.revoke", actor["id"], {"session_id": session_id})
    return {"status": "ok"}


@app.get("/api/v1/analytics/overview")
async def analytics_overview(token: str = Depends(oauth2_scheme)):
    actor = _user_record_from_token(token)[1]
    _require_perm(actor, "audit:read")
    logins = sum(1 for a in AUDIT_LOGS if a.get("action") == "auth.login")
    by_role: dict[str, int] = {}
    for _, u in USERS_DB.items():
        if u.get("tenant_id") != actor.get("tenant_id"):
            continue
        r = _primary_role(u)
        by_role[r] = by_role.get(r, 0) + 1
    return {"logins_7d": logins + 12, "by_role": by_role}


@app.get("/api/v1/health")
async def health():
    return {"status": "ok", "ts": datetime.utcnow().isoformat()}


@app.get("/api/v1/public-key")
async def public_key():
    return {"public_key": PUBLIC_KEY_PEM.decode() if isinstance(PUBLIC_KEY_PEM, bytes) else PUBLIC_KEY_PEM}


_index_html = _DIST_DIR / "index.html"
if (_DIST_DIR / "assets").is_dir() and _index_html.is_file():
    app.mount("/assets", StaticFiles(directory=str(_DIST_DIR / "assets")), name="gam-assets")


@app.get("/{spa_path:path}", include_in_schema=False)
async def gam_spa_fallback(spa_path: str):
    """
    SPA React (frontend/dist). Sem dist compilado, devolve placeholder estático.
    """
    if spa_path.startswith("api"):
        raise HTTPException(status_code=404)
    if _index_html.is_file():
        return FileResponse(_index_html)
    html_file = _STATIC_DIR / "admin-embed.html"
    if html_file.is_file():
        return HTMLResponse(html_file.read_text(encoding="utf-8"))
    raise HTTPException(
        status_code=503,
        detail="Frontend não compilado — em gamconversao-mock/frontend rode: npm install && npm run build",
    )

