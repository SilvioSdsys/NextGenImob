#!/usr/bin/env python3
"""
Entry-point compatível com a estrutura real do projeto.

Uso (conforme Prompt 1-G):
  cd backend
  python scripts/seed_dev.py

Implementação:
  Este arquivo delega para o seed existente em ../scripts/seed_dev.py (na raiz do monorepo),
  evitando duplicar lógica e mantendo compatibilidade com o que já funciona.
"""

from __future__ import annotations

import runpy
from pathlib import Path


def main() -> None:
    backend_dir = Path(__file__).resolve().parents[1]
    repo_root = backend_dir.parent
    seed_path = repo_root / "scripts" / "seed_dev.py"
    if not seed_path.exists():
        raise SystemExit(f"Seed não encontrado: {seed_path}")
    runpy.run_path(str(seed_path), run_name="__main__")


if __name__ == "__main__":
    main()

