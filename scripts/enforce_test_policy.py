#!/usr/bin/env python3
"""
Falha quando código muda sem teste correspondente no mesmo domínio.

Regras:
- Mudou `backend/app/**/*.py`  -> exige mudança em `backend/tests/test_*.py`
- Mudou `web/src/**/*.{ts,tsx}` -> exige mudança em `web/src/**/*.test.{ts,tsx}`

Uso (raiz do repo):
  python scripts/enforce_test_policy.py
  python scripts/enforce_test_policy.py --base-ref origin/develop
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _run_git_diff(base_ref: str | None) -> list[str]:
    if base_ref:
        cmd = ["git", "diff", "--name-only", f"{base_ref}...HEAD"]
    else:
        cmd = ["git", "diff", "--name-only", "HEAD~1...HEAD"]
    try:
        out = subprocess.check_output(cmd, cwd=ROOT, text=True, stderr=subprocess.STDOUT)
    except subprocess.CalledProcessError as e:
        print(f"enforce_test_policy: não foi possível obter diff ({' '.join(cmd)}).", file=sys.stderr)
        print(e.output, file=sys.stderr)
        return []
    return [line.strip().replace("\\", "/") for line in out.splitlines() if line.strip()]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-ref", default=None, help="Base git para comparação, ex.: origin/develop")
    args = parser.parse_args()

    changed = _run_git_diff(args.base_ref)
    if not changed:
        print("enforce_test_policy: sem alterações detectadas (ou diff indisponível).")
        return 0

    backend_code_changed = any(p.startswith("backend/app/") and p.endswith(".py") for p in changed)
    backend_tests_changed = any(p.startswith("backend/tests/") and p.endswith(".py") for p in changed)

    web_code_changed = any(
        p.startswith("web/src/") and (p.endswith(".ts") or p.endswith(".tsx")) and ".test." not in p
        for p in changed
    )
    web_tests_changed = any(
        p.startswith("web/src/") and (p.endswith(".test.ts") or p.endswith(".test.tsx"))
        for p in changed
    )

    errors: list[str] = []
    if backend_code_changed and not backend_tests_changed:
        errors.append(
            "Mudanças em backend/app sem testes em backend/tests. "
            "Adicione/atualize pelo menos um test_*.py."
        )
    if web_code_changed and not web_tests_changed:
        errors.append(
            "Mudanças em web/src sem testes em web/src/**/*.test.ts(x). "
            "Adicione/atualize pelo menos um teste de frontend."
        )

    if errors:
        print("enforce_test_policy: FALHOU", file=sys.stderr)
        for err in errors:
            print(f"- {err}", file=sys.stderr)
        return 1

    print("enforce_test_policy: OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

