#!/usr/bin/env python3
"""
Gate único de qualidade para rodar localmente antes de push/PR.

Executa:
1) project_health_check
2) enforce_test_policy
3) web tests + web build
4) backend pytest (suite completa por padrão)

Uso:
  python scripts/qa_gate.py
  python scripts/qa_gate.py --fast
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
import shutil
import socket
from urllib.parse import urlparse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def run_step(name: str, cmd: list[str], cwd: Path, env: dict[str, str] | None = None) -> None:
    print(f"\n=== {name} ===")
    print(f"$ {' '.join(cmd)}")
    merged_env = os.environ.copy()
    if env:
        merged_env.update(env)
    resolved = list(cmd)
    if os.name == "nt" and resolved and resolved[0] == "npm":
        resolved[0] = shutil.which("npm.cmd") or "npm.cmd"
    result = subprocess.run(resolved, cwd=cwd, env=merged_env)
    if result.returncode != 0:
        raise SystemExit(result.returncode)


def ensure_postgres_reachable(db_url: str) -> None:
    parsed = urlparse(db_url)
    host = parsed.hostname or "localhost"
    port = parsed.port or 5432
    try:
        with socket.create_connection((host, port), timeout=2):
            return
    except OSError as exc:
        print(
            "qa_gate: PostgreSQL indisponível para testes.\n"
            f"- TEST_DATABASE_URL: {db_url}\n"
            f"- Erro de conexão: {exc}\n"
            "Ajuste TEST_DATABASE_URL para seu Postgres local e tente novamente.",
            file=sys.stderr,
        )
        raise SystemExit(2)


def load_env_file(path: Path) -> dict[str, str]:
    if not path.is_file():
        return {}
    values: dict[str, str] = {}
    for raw in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        key = k.strip()
        val = v.strip().strip('"').strip("'")
        if key:
            values[key] = val
    return values


def load_first_existing(candidates: list[Path]) -> tuple[dict[str, str], Path | None]:
    for path in candidates:
        values = load_env_file(path)
        if values:
            return values, path
    return {}, None


def normalize_asyncpg_url(url: str) -> str:
    value = (url or "").strip()
    if not value:
        return value
    return (
        value.replace("postgresql+psycopg2://", "postgresql+asyncpg://", 1)
        .replace("postgresql+psycopg://", "postgresql+asyncpg://", 1)
        .replace("postgresql://", "postgresql+asyncpg://", 1)
    )


def resolve_test_database_url() -> str:
    explicit = os.environ.get("TEST_DATABASE_URL")
    if explicit:
        return explicit

    env_test_values, env_test_path = load_first_existing([ROOT / ".env.test", ROOT / "backend" / ".env.test"])
    if env_test_values.get("TEST_DATABASE_URL"):
        print(f"qa_gate: TEST_DATABASE_URL carregado de {env_test_path}")
        return env_test_values["TEST_DATABASE_URL"]

    backend_env = load_env_file(ROOT / "backend" / ".env")
    if backend_env.get("DATABASE_URL"):
        print("qa_gate: usando DATABASE_URL de backend/.env como base de teste")
        return normalize_asyncpg_url(backend_env["DATABASE_URL"])

    root_env = load_env_file(ROOT / ".env")
    if root_env.get("DATABASE_URL"):
        print("qa_gate: usando DATABASE_URL de .env (raiz) como base de teste")
        return normalize_asyncpg_url(root_env["DATABASE_URL"])

    return "postgresql+asyncpg://postgres:postgres@localhost:5432/nextgen_test"


def load_env_test_file() -> dict[str, str]:
    candidates = [ROOT / ".env.test", ROOT / "backend" / ".env.test"]
    for path in candidates:
        if not path.is_file():
            continue
        values = load_env_file(path)
        if values:
            print(f"qa_gate: carregado arquivo de ambiente de teste: {path}")
            return values
    return {}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--fast",
        action="store_true",
        help="Executa backend smoke (visitas) em vez da suíte backend completa",
    )
    args = parser.parse_args()

    run_step("Health check de padrões", ["python", "scripts/project_health_check.py"], ROOT)
    run_step("Política de testes", ["python", "scripts/enforce_test_policy.py"], ROOT)
    run_step("Web testes", ["npm", "run", "test"], ROOT / "web")
    run_step("Web build", ["npm", "run", "build"], ROOT / "web")

    _ = load_env_test_file()
    test_db_url = resolve_test_database_url()

    backend_env = {
        "PYTHONPATH": ".",
        "TEST_DATABASE_URL": test_db_url,
    }
    ensure_postgres_reachable(backend_env["TEST_DATABASE_URL"])
    if args.fast:
        run_step(
            "Backend smoke (visitas)",
            ["python", "-m", "pytest", "tests/test_visits_flow.py", "tests/test_visit_schedules_flow.py", "-v", "--tb=short"],
            ROOT / "backend",
            env=backend_env,
        )
    else:
        run_step(
            "Backend suíte completa",
            ["python", "-m", "pytest", "-v", "--tb=short"],
            ROOT / "backend",
            env=backend_env,
        )

    print("\nQA gate concluído com sucesso.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

