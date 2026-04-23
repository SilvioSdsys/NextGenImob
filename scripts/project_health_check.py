#!/usr/bin/env python3
"""
Verificações rápidas de sanidade do repositório (sem subir servidores).

Uso (na raiz do repo):
  python scripts/project_health_check.py

Falha com código != 0 se encontrar padrões que costumam gerar bugs em produção
(ex.: desempacotar `__dict__` de instância SQLAlchemy em schemas Pydantic → 500).
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# Desempacotar __dict__ do ORM em construtores Pydantic / dict responses.
FORBIDDEN_ORM_DICT_UNPACK = re.compile(
    r"\*\*\s*[a-zA-Z_][a-zA-Z0-9_]*\s*\.\s*__dict__",
    re.MULTILINE,
)


def scan_backend_app() -> list[tuple[Path, int, str]]:
    hits: list[tuple[Path, int, str]] = []
    app_root = ROOT / "backend" / "app"
    if not app_root.is_dir():
        return hits
    for path in sorted(app_root.rglob("*.py")):
        if "__pycache__" in path.parts:
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        for i, line in enumerate(text.splitlines(), start=1):
            if FORBIDDEN_ORM_DICT_UNPACK.search(line):
                stripped = line.strip()
                if stripped.startswith("#"):
                    continue
                hits.append((path.relative_to(ROOT), i, stripped))
    return hits


def main() -> int:
    problems: list[str] = []
    for rel, lineno, line in scan_backend_app():
        problems.append(f"  {rel}:{lineno}: {line}")

    if problems:
        print(
            "project_health_check: padrão proibido em backend/app "
            "(desempacotar .__dict__ de instância ORM em resposta Pydantic):\n"
            + "\n".join(problems),
            file=sys.stderr,
        )
        return 1

    print("project_health_check: OK (backend/app sem **orm.__dict__)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
