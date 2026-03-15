#!/usr/bin/env python3
"""
Launcher que roda o seed em um subprocesso com ambiente só-ASCII.
Use quando o seed falhar com UnicodeDecodeError (byte 0xe7) no Windows:
  cd backend
  python ..\scripts\run_seed_safe.py
"""
import os
import subprocess
import sys
from pathlib import Path

def main():
    script_dir = Path(__file__).resolve().parent
    repo_root = script_dir.parent
    backend_dir = repo_root / "backend"
    seed_script = script_dir / "seed_dev.py"

    # Ler .env e montar env só com valores ASCII (evita libpq ler USERPROFILE/APPDATA com ç)
    env_path = backend_dir / ".env"
    env = {}
    # Variáveis mínimas para o processo filho (evitar paths com acento)
    for key in ("SYSTEMROOT", "TEMP", "TMP", "COMSPEC", "PATHEXT"):
        v = os.environ.get(key)
        if v and v.isascii():
            env[key] = v
    # PATH: se tiver não-ASCII (ex.: usuário com ç), libpq pode dar 0xe7. Usar PATH só-ASCII.
    path = os.environ.get("PATH", "")
    if path.isascii():
        env["PATH"] = path
    else:
        # Incluir System32 e o venv do backend para o Python do venv funcionar
        sysroot = os.environ.get("SystemRoot", "C:\\Windows")
        venv_bin = backend_dir / ".venv" / "Scripts"
        env["PATH"] = str(venv_bin) + os.pathsep + sysroot + "\\System32"

    if env_path.exists():
        with open(env_path, encoding="utf-8", errors="replace") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, _, v = line.partition("=")
                k = k.strip().strip("\ufeff")
                v = v.strip()
                if (v.startswith('"') and v.endswith('"')) or (v.startswith("'") and v.endswith("'")):
                    v = v[1:-1].replace("\\n", "\n")
                # Só colocar no env se for ASCII (evita 0xe7 no psycopg2)
                if v.isascii():
                    env[k] = v
                elif k == "DATABASE_URL":
                    env[k] = "postgresql+asyncpg://postgres:postgres@localhost:5432/nextgenimob"

    # Executar o seed no processo filho com esse ambiente
    result = subprocess.run(
        [sys.executable, str(seed_script)],
        cwd=str(backend_dir),
        env=env,
    )
    sys.exit(result.returncode)

if __name__ == "__main__":
    main()
