#!/usr/bin/env python3
"""
Health check do ambiente de desenvolvimento NextGen Imob.

Uso:
  cd backend
  python scripts/check_env.py

Verifica:
  ① PostgreSQL acessível e migration aplicada (tabela leads existe)
  ② Redis acessível
  ③ GamConversao Mock respondendo em :8001
  ④ Backend NextGen respondendo em :8000 (/health)
  ⑤ JWT do mock é aceito pelo backend
  ⑥ Banco tem dados mínimos (developments + leads)
  ⑦ Variáveis opcionais (warn, não falha)

Observações:
  - Este script roda fora do servidor FastAPI; usa conexões diretas (asyncpg/redis/httpx).
  - Ele tenta ler o arquivo .env no diretório atual (backend/.env). Se você rodar da raiz,
    ele também tenta backend/.env.
"""

from __future__ import annotations

import asyncio
import os
import sys
from pathlib import Path
from typing import Any

import httpx

OK = "[OK]"
FAIL = "[FAIL]"
WARN = "[WARN]"
ARROW = "  ->"

errors: list[str] = []
warnings: list[str] = []


def _load_env_best_effort() -> None:
    """
    Carrega variáveis de um arquivo .env (sem depender de libs externas).
    Prioridade: ./ .env (rodando de backend/) e depois backend/.env (rodando da raiz).
    """
    candidates = [Path(".env"), Path("backend/.env")]
    env_file = next((p for p in candidates if p.exists()), None)
    if not env_file:
        warnings.append("env_missing")
        return

    try:
        content = env_file.read_text(encoding="utf-8", errors="replace")
    except Exception:
        warnings.append("env_unreadable")
        return

    parsed: dict[str, str] = {}

    for raw in content.splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, _, v = line.partition("=")
        k = k.strip().lstrip("\ufeff")
        v = v.strip()
        if (v.startswith('"') and v.endswith('"')) or (v.startswith("'") and v.endswith("'")):
            v = v[1:-1]
        v = v.replace("\\n", "\n")
        parsed[k] = v

    # Não sobrescreve variáveis já setadas no ambiente,
    # mas respeita o ÚLTIMO valor definido dentro do arquivo .env.
    for k, v in parsed.items():
        os.environ.setdefault(k, v)


def _get_backend_settings() -> Any:
    """
    Importa settings do backend. Isso é a fonte de verdade das URLs/variáveis.
    """
    backend_dir = Path(__file__).resolve().parents[1]  # backend/
    if str(backend_dir) not in sys.path:
        sys.path.insert(0, str(backend_dir))
    from app.core.config import settings  # noqa: WPS433 (import runtime)

    return settings


def _pg_dsn_from_database_url(database_url: str) -> str:
    # asyncpg usa postgresql:// (não postgresql+asyncpg://)
    return (
        database_url.replace("postgresql+asyncpg://", "postgresql://")
        .replace("postgresql+psycopg2://", "postgresql://")
        .replace("postgresql+psycopg://", "postgresql://")
    )


async def check_postgres():
    try:
        import asyncpg
        from urllib.parse import urlparse, urlunparse
        import sys as _sys, os as _os
        _sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
        from app.core.config import settings

        # Converter URL de forma robusta — troca o scheme independente do formato
        raw = str(settings.DATABASE_URL)
        parsed = urlparse(raw)
        pg_url = urlunparse(parsed._replace(scheme="postgresql"))

        conn = await asyncpg.connect(pg_url)
        await conn.fetchval("SELECT 1")
        exists = await conn.fetchval(
            "SELECT EXISTS(SELECT 1 FROM information_schema.tables WHERE table_name='leads')"
        )
        await conn.close()
        if exists:
            print(f"{OK} PostgreSQL: conectado, tabela 'leads' existe")
        else:
            print(f"{FAIL} PostgreSQL: conectado MAS migration não aplicada")
            print(f"{ARROW} cd backend && alembic upgrade head")
            errors.append("migration_not_applied")
    except Exception as e:
        print(f"{FAIL} PostgreSQL: {e}")
        print(f"{ARROW} Verifique se o Postgres está rodando e se DATABASE_URL está correto no backend/.env")
        errors.append("postgres_down")


async def check_redis(redis_url: str) -> None:
    try:
        import redis.asyncio as aioredis

        r = aioredis.from_url(redis_url)
        try:
            await r.ping()
        finally:
            await r.aclose()
        print(f"{OK} Redis: conectado")
    except Exception as e:
        print(f"{FAIL} Redis: {e}")
        print(f"{ARROW} Verifique se o Redis está rodando e se REDIS_URL está correto no backend/.env")
        errors.append("redis_down")


async def check_gamconversao_mock(gc_api_url: str) -> bool:
    try:
        url = gc_api_url.rstrip("/") + "/api/v1/health"
        async with httpx.AsyncClient(timeout=3) as client:
            r = await client.get(url)
            r.raise_for_status()
        print(f"{OK} GamConversao Mock: respondendo em {url}")
        return True
    except Exception:
        print(f"{FAIL} GamConversao Mock: não está respondendo")
        print(f"{ARROW} cd gamconversao-mock && uvicorn main:app --port 8001 --reload")
        errors.append("gamconversao_down")
        return False


async def check_backend() -> bool:
    try:
        async with httpx.AsyncClient(timeout=3) as client:
            r = await client.get("http://localhost:8000/health")
            r.raise_for_status()
            data = r.json()
        services = (data or {}).get("services") or {}
        db_ok = (services.get("database") or {}).get("status") == "ok"
        redis_ok = (services.get("redis") or {}).get("status") == "ok"
        status = f"db={'ok' if db_ok else 'FAIL'} redis={'ok' if redis_ok else 'FAIL'}"
        if db_ok and redis_ok:
            print(f"{OK} Backend NextGen: respondendo em :8000 ({status})")
            return True
        print(f"{FAIL} Backend NextGen: health parcial ({status})")
        errors.append("backend_health_partial")
        return False
    except Exception:
        print(f"{FAIL} Backend NextGen: não está respondendo em :8000")
        print(f"{ARROW} cd backend && uvicorn app.main:app --reload --port 8000")
        errors.append("backend_down")
        return False


async def _login_mock_and_get_token() -> str | None:
    try:
        async with httpx.AsyncClient(timeout=5) as client:
            r = await client.post(
                "http://localhost:8001/api/v1/auth/login",
                json={"email": "admin@nextgen.dev", "password": "admin123"},
            )
            r.raise_for_status()
            return (r.json() or {}).get("access_token")
    except Exception:
        return None


async def check_jwt_validation(backend_ok: bool, mock_ok: bool) -> None:
    if not backend_ok or not mock_ok:
        print(f"{WARN} JWT: pulando (backend ou mock offline)")
        warnings.append("jwt_skipped")
        return

    token = await _login_mock_and_get_token()
    if not token:
        print(f"{FAIL} JWT: não foi possível obter token do mock")
        errors.append("mock_login_failed")
        return

    try:
        async with httpx.AsyncClient(timeout=5) as client:
            r = await client.get(
                "http://localhost:8000/api/v1/leads/",
                headers={"Authorization": f"Bearer {token}"},
                params={"page_size": 1},
            )
        if r.status_code == 200:
            print(f"{OK} JWT: token do mock aceito pelo backend")
        elif r.status_code == 401:
            print(f"{FAIL} JWT: token rejeitado (401)")
            print(f"{ARROW} Verifique `GAMCONVERSAO_PUBLIC_KEY` no backend/.env (copiar do mock /api/v1/public-key)")
            errors.append("jwt_rejected")
        else:
            print(f"{WARN} JWT: resposta inesperada do backend: HTTP {r.status_code}")
            warnings.append("jwt_unexpected_status")
    except Exception as e:
        print(f"{WARN} JWT: erro ao testar: {e}")
        warnings.append("jwt_check_failed")


async def check_seed(backend_ok: bool, mock_ok: bool) -> None:
    if not backend_ok or not mock_ok:
        print(f"{WARN} Seed: pulando (backend ou mock offline)")
        warnings.append("seed_skipped")
        return

    token = await _login_mock_and_get_token()
    if not token:
        print(f"{WARN} Seed: pulando (não conseguiu logar no mock)")
        warnings.append("seed_mock_login_failed")
        return

    try:
        async with httpx.AsyncClient(timeout=8) as client:
            devs_r = await client.get(
                "http://localhost:8000/api/v1/developments/",
                headers={"Authorization": f"Bearer {token}"},
                params={"page_size": 3},
            )
            leads_r = await client.get(
                "http://localhost:8000/api/v1/leads/",
                headers={"Authorization": f"Bearer {token}"},
                params={"page_size": 5},
            )

        devs_ok = devs_r.status_code == 200 and isinstance(devs_r.json(), list)
        devs_count = len(devs_r.json()) if devs_ok else 0

        leads_json = leads_r.json() if leads_r.status_code == 200 else {}
        total_leads = int((leads_json or {}).get("total") or 0)

        if total_leads > 0 and devs_count > 0:
            print(f"{OK} Seed: {total_leads} lead(s), {devs_count} development(s) no banco")
        else:
            print(f"{WARN} Seed: dados insuficientes (leads={total_leads}, developments={devs_count})")
            print(f"{ARROW} cd backend && python scripts/seed_dev.py")
            warnings.append("seed_not_run")
    except Exception as e:
        print(f"{WARN} Seed: não foi possível verificar via API: {e}")
        warnings.append("seed_check_failed")


def check_optional_vars() -> None:
    checks = [
        ("EXPO_ACCESS_TOKEN", "Push notifications não funcionarão em dispositivo real"),
        ("OPENAI_API_KEY", "Transcrição e rotinas AI ficarão degradadas"),
        ("ZAPI_INSTANCE_ID", "WhatsApp automático não enviará mensagens"),
        ("STORAGE_BUCKET", "Upload para S3 não funcionará (use storage local em dev)"),
    ]
    for var, msg in checks:
        v = (os.environ.get(var) or "").strip()
        if not v:
            print(f"{WARN} {var}: não configurado — {msg}")
            warnings.append(f"missing_{var.lower()}")
        else:
            print(f"{OK} {var}: configurado")


async def main() -> None:
    print("\n[CHECK] NextGen Imob - Health Check do Ambiente\n")
    print("-" * 60)

    _load_env_best_effort()
    settings = _get_backend_settings()

    await check_postgres()
    await check_redis(str(settings.REDIS_URL))
    mock_ok = await check_gamconversao_mock(str(settings.GAMCONVERSAO_API_URL))
    backend_ok = await check_backend()
    await check_jwt_validation(backend_ok, mock_ok)
    await check_seed(backend_ok, mock_ok)

    print("\n--- Variaveis Opcionais ---")
    check_optional_vars()

    print("\n" + "-" * 60)
    if errors:
        print(f"\n{FAIL} {len(errors)} problema(s) crítico(s):")
        for e in errors:
            print(f"   - {e}")
        print("\nResolva os erros acima antes de abrir o frontend.\n")
        raise SystemExit(1)

    if warnings:
        print(f"\n{WARN} Pronto com {len(warnings)} aviso(s) - funcionalidades podem ficar degradadas.")
    else:
        print(f"\n{OK} Tudo certo! Pode abrir o frontend e o mobile.")

    print("  Web:  http://localhost:5173")
    print("  Docs: http://localhost:8000/docs\n")


if __name__ == "__main__":
    asyncio.run(main())

