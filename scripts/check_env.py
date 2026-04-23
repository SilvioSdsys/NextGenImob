#!/usr/bin/env python3
"""
Verifica se o ambiente está pronto para testar frontend e mobile.
Uso: python scripts/check_env.py   (a partir da raiz do monorepo)

Verificações:
  ① PostgreSQL acessível + migration aplicada (tabela 'leads' existe)
  ② Redis acessível
  ③ GamConversao Mock respondendo em :8001
  ④ Backend NextGen respondendo em :8000
  ⑤ JWT do mock é aceito pelo backend (valida GAMCONVERSAO_PUBLIC_KEY)
  ⑥ Banco tem dados de seed (Kanban não ficará vazio)
  ⑦ Variáveis opcionais (avisa, não bloqueia)
"""
import asyncio
import sys
from pathlib import Path

import httpx

OK = "✅"
FAIL = "❌"
WARN = "⚠️ "

errors = []
warnings = []


def _get_database_url_from_env() -> str:
    """Lê DATABASE_URL do backend/.env em UTF-8 (evita UnicodeDecodeError no Windows)."""
    env_path = Path(__file__).resolve().parent.parent / "backend" / ".env"
    if not env_path.exists():
        return "postgresql://postgres:postgres@localhost:5432/nextgenimob"
    url = "postgresql://postgres:postgres@localhost:5432/nextgenimob"
    with open(env_path, encoding="utf-8", errors="replace") as f:
        for line in f:
            line = line.strip()
            if line.startswith("DATABASE_URL="):
                raw = line.split("=", 1)[1].strip()
                if raw.startswith('"') and raw.endswith('"') or raw.startswith("'") and raw.endswith("'"):
                    raw = raw[1:-1]
                url = raw.replace("postgresql+asyncpg://", "postgresql://").replace("postgresql+psycopg2://", "postgresql://")
                break
    return url


async def check_postgres() -> bool:
    try:
        import asyncpg

        url = _get_database_url_from_env()
        conn = await asyncpg.connect(url)
        ok = await conn.fetchval(
            "SELECT EXISTS(SELECT 1 FROM information_schema.tables WHERE table_name='leads')"
        )
        await conn.close()
        if ok:
            print(f"{OK} PostgreSQL: conectado, tabela 'leads' existe")
            return True
        print(f"{FAIL} PostgreSQL: conectado, MAS migration não aplicada")
        print("     → cd backend && alembic upgrade head")
        errors.append("migration_not_applied")
        return False
    except Exception as e:
        print(f"{FAIL} PostgreSQL: {e}")
        print("     → Verificar se PostgreSQL está rodando na porta 5432")
        errors.append("postgres_down")
        return False


async def check_redis() -> bool:
    try:
        import redis.asyncio as aioredis

        r = aioredis.from_url("redis://localhost:6379/0")
        await r.ping()
        await r.aclose()
        print(f"{OK} Redis: conectado")
        return True
    except Exception as e:
        print(f"{FAIL} Redis: {e}")
        print("     → Verificar se Redis está rodando na porta 6379")
        errors.append("redis_down")
        return False


async def check_mock() -> bool:
    try:
        async with httpx.AsyncClient(timeout=3) as c:
            (await c.get("http://localhost:8001/api/v1/health")).raise_for_status()
        print(f"{OK} GamConversao Mock: :8001 respondendo")
        return True
    except Exception:
        print(f"{FAIL} GamConversao Mock: não está rodando em :8001")
        print("     → cd gamconversao-mock && uvicorn main:app --port 8001 --reload")
        errors.append("mock_down")
        return False


async def check_backend() -> bool:
    try:
        async with httpx.AsyncClient(timeout=3) as c:
            r = await c.get("http://localhost:8000/health")
            r.raise_for_status()
            data = r.json()
        services = data.get("services") or {}
        db_ok = services.get("database", {}).get("status") == "ok"
        redis_ok = services.get("redis", {}).get("status") == "ok"
        if db_ok and redis_ok:
            print(f"{OK} Backend NextGen: :8000 respondendo (db=ok, redis=ok)")
            return True
        print(
            f"{FAIL} Backend: health parcial (db={services.get('database', {}).get('status')}, redis={services.get('redis', {}).get('status')})"
        )
        errors.append("backend_health_partial")
        return False
    except Exception:
        print(f"{FAIL} Backend NextGen: não está rodando em :8000")
        print("     → cd backend && uvicorn app.main:app --reload --port 8000")
        errors.append("backend_down")
        return False


async def check_jwt(backend_ok: bool, mock_ok: bool):
    if not backend_ok or not mock_ok:
        print(f"{WARN} JWT: pulando (backend ou mock offline)")
        return
    try:
        async with httpx.AsyncClient(timeout=5) as c:
            lr = await c.post(
                "http://localhost:8001/api/v1/auth/login",
                json={"email": "admin@nextgen.dev", "password": "admin123"},
            )
            lr.raise_for_status()
            token = lr.json()["access_token"]

            br = await c.get(
                "http://localhost:8000/api/v1/leads/",
                headers={"Authorization": f"Bearer {token}"},
                params={"page_size": 1},
            )
        if br.status_code == 200:
            print(f"{OK} JWT: token do mock aceito pelo backend")
        elif br.status_code == 401:
            print(f"{FAIL} JWT: token REJEITADO (401)")
            print("     → Verificar GAMCONVERSAO_PUBLIC_KEY em backend/.env")
            print("     → Copiar de http://localhost:8001/api/v1/public-key")
            print("     → Substituir quebras de linha por \\n dentro das aspas duplas")
            errors.append("jwt_rejected")
        else:
            print(f"{WARN} JWT: resposta inesperada {br.status_code}")
    except Exception as e:
        print(f"{WARN} JWT: erro ao testar: {e}")


async def _first_development_id_from_db() -> int | None:
    """Primeiro development_id do tenant 1 (IDs reais após seed múltiplo)."""
    try:
        import asyncpg

        url = _get_database_url_from_env()
        conn = await asyncpg.connect(url)
        try:
            return await conn.fetchval(
                "SELECT id FROM developments WHERE tenant_id = 1 AND deleted_at IS NULL "
                "ORDER BY id LIMIT 1"
            )
        finally:
            await conn.close()
    except Exception:
        return None


async def check_seed(backend_ok: bool, mock_ok: bool):
    if not backend_ok or not mock_ok:
        print(f"{WARN} Seed: pulando (backend ou mock offline)")
        return
    try:
        async with httpx.AsyncClient(timeout=8) as c:
            lr = await c.post(
                "http://localhost:8001/api/v1/auth/login",
                json={"email": "admin@nextgen.dev", "password": "admin123"},
            )
            lr.raise_for_status()
            token = lr.json().get("access_token", "")
            headers = {"Authorization": f"Bearer {token}"}

            devs_resp = await c.get(
                "http://localhost:8000/api/v1/developments/",
                headers=headers,
                params={"page_size": 20},
            )
            first_dev_id = None
            if devs_resp.status_code == 200:
                devs = devs_resp.json()
                if isinstance(devs, list) and devs:
                    first_dev_id = devs[0].get("id")
            if first_dev_id is None:
                first_dev_id = await _first_development_id_from_db()

            lr2 = await c.get(
                "http://localhost:8000/api/v1/leads/",
                headers=headers,
                params={"page_size": 1},
            )
            data = lr2.json() if lr2.status_code == 200 else {}
            total = data.get("total", 0)

        if first_dev_id:
            print(
                f"{OK} Seed: development(s) — primeiro id={first_dev_id} "
                f"(use no webhook: /api/v1/leads/webhook/{first_dev_id})"
            )
        else:
            print(f"{WARN} Seed: nenhum development encontrado (tenant 1)")
            print("     → cd backend && python scripts/seed_dev.py")
            warnings.append("no_developments")

        if total > 0:
            print(f"{OK} Seed: {total} leads no banco")
        else:
            print(f"{WARN} Seed: banco vazio — Kanban ficará vazio")
            print("     → cd backend && python scripts/seed_dev.py")
            warnings.append("seed_not_run")
    except Exception as e:
        print(f"{WARN} Seed: não foi possível verificar ({e})")


async def check_optional_vars():
    env_path = Path(__file__).resolve().parent.parent / "backend" / ".env"
    if not env_path.exists():
        print(f"{WARN} backend/.env não encontrado — copiar de backend/.env.example")
        warnings.append("env_missing")
        return

    content = env_path.read_text(encoding="utf-8", errors="replace")
    checks = [
        (
            "EXPO_ACCESS_TOKEN",
            "Push não chegará em dispositivo real (roleta testável via URL manual no simulador)",
        ),
        (
            "OPENAI_API_KEY",
            "Transcrições ficarão em 'pending' — implementar Bloco C do Prompt 1-F",
        ),
        (
            "ZAPI_INSTANCE_ID",
            "WhatsApp automático desativado — link wa.me ainda é retornado",
        ),
        (
            "AWS_S3_BUCKET",
            "Upload de áudio retornará 500 — implementar Bloco C do Prompt 1-F",
        ),
    ]
    for var, msg in checks:
        line = next((l for l in content.splitlines() if l.strip().startswith(var + "=")), "")
        value = line.split("=", 1)[1].strip().strip('"').strip("'") if "=" in line else ""
        if value and value.upper() not in ("COLE_AQUI", ""):
            print(f"{OK} {var}: configurado")
        else:
            print(f"{WARN} {var}: vazio — {msg}")
            warnings.append(f"missing_{var.lower()}")


async def main():
    print("\n🔍 NextGen Imob — Health Check\n" + "─" * 50)

    pg_ok = await check_postgres()
    _ = await check_redis()
    mock_ok = await check_mock()
    backend_ok = await check_backend()
    await check_jwt(backend_ok, mock_ok)
    await check_seed(backend_ok, mock_ok)

    print("\n─── Variáveis Opcionais " + "─" * 26)
    await check_optional_vars()

    print("\n" + "─" * 50)
    if errors:
        print(f"\n{FAIL} {len(errors)} erro(s) crítico(s) — resolver antes de abrir o browser:\n")
        for e in errors:
            print(f"   • {e}")
        sys.exit(1)
    elif warnings:
        print(f"\n{WARN} Pronto com {len(warnings)} aviso(s). Fluxo básico funciona.")
        print("   Veja os avisos acima para habilitar funcionalidades opcionais.\n")
    else:
        print(f"\n{OK} Tudo OK! Pode abrir:\n")
        print("   Web:  http://localhost:5173")
        print("   Docs: http://localhost:8000/docs\n")


if __name__ == "__main__":
    asyncio.run(main())
