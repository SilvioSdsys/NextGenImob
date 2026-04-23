"""FastAPI app factory — sem create_all(), apenas Alembic."""
import logging
import warnings
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI, WebSocket, Query
from fastapi.responses import JSONResponse

# SlowAPI usa config_filename="" para não ler .env (evita UnicodeDecodeError no Windows).
# Starlette Config emite UserWarning quando o arquivo não existe; suprimimos só esse aviso.
warnings.filterwarnings(
    "ignore",
    message="Config file '' not found.",
    module="starlette.config",
)
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import Response
from fastapi.middleware.cors import CORSMiddleware
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from sqlalchemy import text

# 1. PRIMEIRO: importar settings (carrega o .env via singleton)
from app.core.config import settings
# 2. DEPOIS: módulos que dependem de settings
from app.core.database import engine
from app.core.inventory_ws_manager import inventory_manager
from app.core.redis_client import aclose_redis_pool
from app.api.v1 import api_router
from app.api.v1 import health as health_router
from app.api.v1.inventory_ws import handle_inventory_websocket


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Verifica conexões no startup; inicia e encerra InventoryConnectionManager."""
    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
    except Exception as e:
        logging.critical("Banco inacessível no startup: %s", e)
        raise RuntimeError(f"Startup abortado: banco inacessível — {e}") from e
    # Aviso se a chave do GamConversao não estiver configurada (login com mock retorna 401)
    try:
        key = settings.GAMCONVERSAO_PUBLIC_KEY or ""
        if "COLE_AQUI" in key or "BEGIN PUBLIC KEY" not in key or len(key) < 100:
            import logging
            logging.getLogger("uvicorn.error").warning(
                "GAMCONVERSAO_PUBLIC_KEY inválida ou placeholder. "
                "Para o front aceitar o login do mock (8001), obtenha a chave em "
                "http://localhost:8001/api/v1/public-key e configure em backend/.env"
            )
    except Exception:
        pass
    # WebSocket de inventário: Redis Pub/Sub
    await inventory_manager.startup(settings.REDIS_URL)
    yield
    await inventory_manager.shutdown()
    await aclose_redis_pool()
    await engine.dispose()


def create_app() -> FastAPI:
    app = FastAPI(
        title="NextGen Imob API",
        version="0.1.0",
        lifespan=lifespan,
    )

    # Lista explícita de origens (nunca "*" com allow_credentials=True — o browser rejeita)
    origins = list(settings.CORS_ORIGINS_LIST)
    for origin in ("http://localhost:5173", "http://localhost:5174", "http://localhost:8083", "http://localhost:3000"):
        if origin not in origins:
            origins.append(origin)
    if settings.ENVIRONMENT == "development":
        logging.getLogger(__name__).info("CORS allow_origins: %s", origins)

    # Garantir CORS em TODAS as respostas (incl. 500 e OPTIONS) — evita "No 'Access-Control-Allow-Origin'"
    _allowed_origins = set(origins)

    class EnsureCORSHeadersMiddleware(BaseHTTPMiddleware):
        async def dispatch(self, request, call_next):
            origin = request.headers.get("origin")

            # Responder preflight OPTIONS diretamente — sem chamar call_next
            if request.method == "OPTIONS" and origin in _allowed_origins:
                return Response(
                    status_code=200,
                    headers={
                        "Access-Control-Allow-Origin": origin,
                        "Access-Control-Allow-Credentials": "true",
                        "Access-Control-Allow-Methods": "GET, POST, PUT, PATCH, DELETE, OPTIONS",
                        "Access-Control-Allow-Headers": "Authorization, Content-Type",
                        "Access-Control-Max-Age": "600",
                    }
                )

            response = await call_next(request)

            if origin and origin in _allowed_origins:
                response.headers["Access-Control-Allow-Origin"] = origin
                response.headers["Access-Control-Allow-Credentials"] = "true"

            return response

    app.add_middleware(EnsureCORSHeadersMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["*"],
    )

    @app.exception_handler(Exception)
    async def global_exception_handler(request, exc):
        """Resposta 500 com corpo JSON e headers CORS (senão o browser bloqueia e mostra CORS em vez de 500)."""
        logging.getLogger(__name__).exception("Unhandled exception: %s", exc)
        response = JSONResponse(
            status_code=500,
            content={"detail": "Erro interno do servidor"},
        )
        origin = request.headers.get("origin")
        if origin and origin in _allowed_origins:
            response.headers["Access-Control-Allow-Origin"] = origin
            response.headers["Access-Control-Allow-Credentials"] = "true"
        return response

    from slowapi import Limiter
    from slowapi.util import get_remote_address
    # config_filename="" evita que o Starlette leia .env com encoding padrão (cp1252 no Windows),
    # o que causaria UnicodeDecodeError se o .env tiver caracteres UTF-8. Variáveis vêm do singleton settings.
    limiter = Limiter(key_func=get_remote_address, config_filename="")
    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

    app.include_router(health_router.router)
    app.include_router(api_router, prefix="/api/v1")

    # Alias: front com VITE_WS_URL=ws://localhost:8000 usa /ws/inventory/... (sem /api/v1)
    @app.websocket("/ws/inventory/{development_id}")
    async def inventory_websocket_root(
        websocket: WebSocket,
        development_id: int,
        token: str = Query(..., description="JWT"),
    ):
        await handle_inventory_websocket(websocket, development_id, token)

    return app


app = create_app()
